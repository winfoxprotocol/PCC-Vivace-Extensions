"""
Production-Grade Network Simulator for PCC Vivace
Accurately simulates bottleneck link with proper queuing, loss, and delay

Key Features:
- Accurate throughput calculation (respects bandwidth limits)
- Per-window metrics (not cumulative)
- Realistic queue management
- Separate random loss and congestion loss
- Per-packet timing accuracy
"""
import numpy as np
from collections import deque
from dataclasses import dataclass
from typing import List, Optional, Tuple, Dict
import logging

logger = logging.getLogger(__name__)


@dataclass
class Packet:
    """Represents a network packet with full timing information"""
    id: int
    flow_id: int
    size: int
    send_time: float  # When sender submitted it
    enqueue_time: Optional[float] = None  # When it entered queue
    dequeue_time: Optional[float] = None  # When it left queue
    arrival_time: Optional[float] = None  # When receiver got it
    dropped: bool = False
    drop_reason: Optional[str] = None  # 'random_loss', 'congestion_loss'

    def get_rtt(self) -> Optional[float]:
        """Calculate RTT for this packet"""
        if self.arrival_time is not None and not self.dropped:
            return (self.arrival_time - self.send_time) * 1000  # Convert to ms
        return None


class NetworkSimulator:
    """
    Production-grade network bottleneck simulator

    Architecture:
    1. Packets enter via send_packet()
    2. Random loss applied immediately (wireless/corruption)
    3. Queue admission control (congestion loss if full)
    4. Packets transmitted respecting bandwidth
    5. Propagation delay added
    6. Packets arrive at receiver
    """

    def __init__(self, config):
        """
        Initialize network simulator

        Args:
            config: NetworkConfig with bandwidth_mbps, delay_ms, queue_size, loss_rate
        """
        self.config = config
        self.bandwidth_mbps = config.bandwidth_mbps
        self.delay_ms = config.delay_ms
        self.queue_size = config.queue_size
        self.loss_rate = config.loss_rate
        self.queue_type = getattr(config, 'queue_type', 'FIFO')

        # Convert to convenient units
        self.bandwidth_bps = self.bandwidth_mbps * 1e6
        self.delay_s = self.delay_ms / 1000.0

        # Queue state
        self.queue = deque()
        self.current_time = 0.0

        # Transmission state (serialization delay)
        self.transmission_busy_until = 0.0
        self.currently_transmitting = None

        # Packet tracking
        self.packet_counter = 0
        self.all_packets = []  # For debugging/analysis

        # Per-window statistics (reset for each window)
        self.window_stats = {
            'bytes_sent': 0,
            'bytes_acked': 0,
            'packets_sent': 0,
            'packets_acked': 0,
            'packets_dropped_random': 0,
            'packets_dropped_congestion': 0,
            'rtt_samples': [],
            'window_start_time': 0.0
        }

        # Cumulative statistics (for info only)
        self.cumulative_bytes_sent = 0
        self.cumulative_packets_sent = 0
        self.cumulative_packets_dropped = 0

        # Per-flow tracking
        self.flow_stats = {}

        # History for analysis
        self.queue_length_history = []
        self.max_history_length = 10000

        logger.info(f"Network simulator initialized: {self.bandwidth_mbps} Mbps, "
                   f"{self.delay_ms} ms, queue={self.queue_size}, loss={self.loss_rate}")

    def reset_window_stats(self):
        """Reset statistics for new measurement window"""
        self.window_stats = {
            'bytes_sent': 0,
            'bytes_acked': 0,
            'packets_sent': 0,
            'packets_acked': 0,
            'packets_dropped_random': 0,
            'packets_dropped_congestion': 0,
            'rtt_samples': [],
            'window_start_time': self.current_time
        }

    def send_packet(self, size: int, current_time: float, flow_id: int = 0) -> Packet:
        """
        Sender submits packet to network

        Args:
            size: Packet size in bytes
            current_time: Current simulation time
            flow_id: Flow identifier

        Returns:
            Packet object (may be marked as dropped)
        """
        self.current_time = max(self.current_time, current_time)

        # Create packet
        packet = Packet(
            id=self.packet_counter,
            flow_id=flow_id,
            size=size,
            send_time=current_time
        )
        self.packet_counter += 1

        # Update window stats
        self.window_stats['packets_sent'] += 1
        self.window_stats['bytes_sent'] += size

        # Update cumulative stats
        self.cumulative_packets_sent += 1
        self.cumulative_bytes_sent += size

        # Initialize flow stats if needed
        if flow_id not in self.flow_stats:
            self.flow_stats[flow_id] = {
                'packets_sent': 0,
                'packets_acked': 0,
                'packets_dropped': 0,
                'bytes_sent': 0
            }
        self.flow_stats[flow_id]['packets_sent'] += 1

        # Apply random loss (wireless, corruption, etc.)
        if np.random.random() < self.loss_rate:
            packet.dropped = True
            packet.drop_reason = 'random_loss'
            self.window_stats['packets_dropped_random'] += 1
            self.cumulative_packets_dropped += 1
            self.flow_stats[flow_id]['packets_dropped'] += 1
            logger.debug(f"Packet {packet.id} dropped (random loss)")
            return packet

        # Check queue capacity (congestion loss)
        if len(self.queue) >= self.queue_size:
            packet.dropped = True
            packet.drop_reason = 'congestion_loss'
            self.window_stats['packets_dropped_congestion'] += 1
            self.cumulative_packets_dropped += 1
            self.flow_stats[flow_id]['packets_dropped'] += 1
            logger.debug(f"Packet {packet.id} dropped (queue full)")
            return packet

        # Successfully enqueued
        packet.enqueue_time = current_time
        self.queue.append(packet)
        self._record_queue_length()

        logger.debug(f"Packet {packet.id} enqueued (queue_len={len(self.queue)})")

        return packet

    def process_queue(self, duration: float) -> List[Packet]:
        """
        Process queue for given duration (simulate link transmission)

        Args:
            duration: Time to advance simulation (seconds)

        Returns:
            List of packets that completed transmission and arrived
        """
        completed_packets = []
        end_time = self.current_time + duration

        while self.current_time < end_time:
            # Check if currently transmitting a packet
            if self.currently_transmitting is not None:
                # Wait for current packet to finish
                if self.transmission_busy_until <= end_time:
                    # Packet completes transmission
                    packet = self.currently_transmitting
                    packet.dequeue_time = self.transmission_busy_until
                    packet.arrival_time = packet.dequeue_time + self.delay_s

                    # Update stats
                    self.window_stats['packets_acked'] += 1
                    self.window_stats['bytes_acked'] += packet.size
                    rtt = packet.get_rtt()
                    if rtt is not None:
                        self.window_stats['rtt_samples'].append(rtt)

                    self.flow_stats[packet.flow_id]['packets_acked'] += 1
                    self.flow_stats[packet.flow_id]['bytes_sent'] += packet.size

                    completed_packets.append(packet)
                    self.all_packets.append(packet)

                    # Advance time to when transmission completed
                    self.current_time = self.transmission_busy_until
                    self.currently_transmitting = None

                    logger.debug(f"Packet {packet.id} transmitted (RTT={rtt:.2f}ms)")
                else:
                    # Still transmitting, advance to end_time
                    self.current_time = end_time
                    break

            # Start transmitting next packet if available
            if len(self.queue) > 0 and self.currently_transmitting is None:
                packet = self.queue.popleft()
                self._record_queue_length()

                # Calculate transmission time (serialization delay)
                transmission_time = (packet.size * 8) / self.bandwidth_bps
                self.transmission_busy_until = self.current_time + transmission_time
                self.currently_transmitting = packet

                logger.debug(f"Started transmitting packet {packet.id} "
                           f"(transmission_time={transmission_time*1000:.2f}ms)")

                # If transmission completes within this window, continue loop
                # Otherwise, break and handle in next process_queue call
                if self.transmission_busy_until > end_time:
                    self.current_time = end_time
                    break
            else:
                # No packets to transmit, advance to end time
                self.current_time = end_time
                break

        return completed_packets

    def get_window_metrics(self, window_duration: float) -> Dict:
        """
        Get metrics for current measurement window

        Args:
            window_duration: Duration of measurement window (seconds)

        Returns:
            Dict with throughput, latency, loss rate
        """
        stats = self.window_stats

        # Throughput: based on actually ACKed bytes (goodput)
        if window_duration > 0 and stats['bytes_acked'] > 0:
            throughput_mbps = (stats['bytes_acked'] * 8) / (window_duration * 1e6)
        else:
            throughput_mbps = 0.0

        # Latency: average RTT
        if stats['rtt_samples']:
            avg_latency_ms = np.mean(stats['rtt_samples'])
            p95_latency_ms = np.percentile(stats['rtt_samples'], 95)
            p99_latency_ms = np.percentile(stats['rtt_samples'], 99)
        else:
            # If no RTT samples, estimate from base RTT + queuing
            avg_queue_len = np.mean(self.queue_length_history[-100:]) if self.queue_length_history else 0
            queuing_delay_ms = (avg_queue_len * 1500 * 8) / self.bandwidth_bps * 1000
            avg_latency_ms = self.delay_ms * 2 + queuing_delay_ms
            p95_latency_ms = avg_latency_ms
            p99_latency_ms = avg_latency_ms

        # Loss rate: packets dropped / packets sent
        total_packets = stats['packets_sent']
        total_dropped = stats['packets_dropped_random'] + stats['packets_dropped_congestion']
        loss_rate = total_dropped / total_packets if total_packets > 0 else 0.0

        metrics = {
            'throughput': throughput_mbps,
            'latency': avg_latency_ms,
            'latency_p95': p95_latency_ms,
            'latency_p99': p99_latency_ms,
            'loss': loss_rate,
            'packets_sent': stats['packets_sent'],
            'packets_acked': stats['packets_acked'],
            'packets_dropped': total_dropped,
            'packets_dropped_random': stats['packets_dropped_random'],
            'packets_dropped_congestion': stats['packets_dropped_congestion'],
            'queue_length': len(self.queue),
            'utilization': throughput_mbps / self.bandwidth_mbps if self.bandwidth_mbps > 0 else 0.0
        }

        return metrics

    def get_rtt_estimate(self) -> float:
        """Estimate current RTT based on queue state"""
        if len(self.queue) > 0:
            # Queuing delay based on current queue
            queuing_delay_ms = (len(self.queue) * 1500 * 8) / self.bandwidth_bps * 1000
            rtt_ms = self.delay_ms * 2 + queuing_delay_ms
        else:
            # Base RTT (no queuing)
            rtt_ms = self.delay_ms * 2

        return rtt_ms

    def _record_queue_length(self):
        """Record current queue length for statistics"""
        self.queue_length_history.append(len(self.queue))
        if len(self.queue_length_history) > self.max_history_length:
            self.queue_length_history.pop(0)

    def get_queue_length(self) -> int:
        """Get current queue occupancy"""
        return len(self.queue)

    def reset(self):
        """Reset simulator to initial state"""
        self.queue.clear()
        self.current_time = 0.0
        self.transmission_busy_until = 0.0
        self.currently_transmitting = None
        self.packet_counter = 0
        self.all_packets.clear()
        self.flow_stats.clear()
        self.queue_length_history.clear()
        self.reset_window_stats()
        self.cumulative_bytes_sent = 0
        self.cumulative_packets_sent = 0
        self.cumulative_packets_dropped = 0
        logger.info("Network simulator reset")


def create_network(bandwidth_mbps=10, delay_ms=50, queue_size=100, loss_rate=0.0):
    """Helper to create network simulator"""
    from .config import NetworkConfig
    config = NetworkConfig(
        bandwidth_mbps=bandwidth_mbps,
        delay_ms=delay_ms,
        queue_size=queue_size,
        loss_rate=loss_rate
    )
    return NetworkSimulator(config)
