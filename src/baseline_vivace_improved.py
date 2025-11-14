#!/usr/bin/env python3
"""
Improved Baseline PCC Vivace Implementation
Fixes: Proper utility calculation, convergence detection, loss tracking
"""
import numpy as np
from typing import Dict, List, Optional, Tuple
import logging

logger = logging.getLogger(__name__)


class BaselineVivaceImproved:
    """
    Improved Baseline PCC Vivace with fixes for:
    1. Proper utility calculation using PCC paper formula
    2. Cumulative loss tracking across simulation
    3. Convergence detection mechanism
    4. Better metric aggregation
    """

    def __init__(self, network, config):
        """Initialize improved Vivace"""
        self.network = network
        self.config = config

        # Vivace parameters
        self.monitor_interval_ms = config.vivace.monitor_interval_ms
        self.learning_rate = config.vivace.learning_rate
        self.rate_min = config.vivace.rate_min
        self.rate_max = config.vivace.rate_max
        self.exploration_factor = config.vivace.exploration_factor
        self.momentum = config.vivace.momentum
        self.rate_steps = config.vivace.rate_steps

        # State
        self.current_rate = 1.0  # Mbps
        self.velocity = 0.0
        self.iteration = 0

        # FIX 1: Cumulative loss tracking (across entire simulation)
        self.cumulative_packets_sent = 0
        self.cumulative_packets_dropped = 0

        # Metrics history
        self.max_history_length = 10000
        self.rate_history = []
        self.throughput_history = []
        self.latency_history = []
        self.loss_history = []  # Cumulative loss rate
        self.utility_history = []
        self.time_history = []
        self.gradient_history = []
        self.convergence_time = None  # FIX 3: Track convergence point

        # Utility function
        from .utility_bank import UtilityFunctionBank
        self.utility_bank = UtilityFunctionBank(config.utilities)
        self.utility_func = self.utility_bank.utility_default

        logger.info(
            f"Improved Baseline Vivace initialized (MI={self.monitor_interval_ms}ms, "
            f"lr={self.learning_rate})"
        )

    def run(self, duration: float) -> Dict:
        """Run Vivace for specified duration"""
        start_time = 0.0
        current_time = start_time
        mi_duration = self.monitor_interval_ms / 1000.0

        logger.info(f"Starting Vivace run for {duration}s")

        while current_time < duration:
            # Run one monitor interval
            mi_result = self.run_monitor_interval(current_time)
            current_time += mi_duration

            # FIX 3: Check for convergence
            if not self.convergence_time:
                converged, conv_time = self._check_convergence()
                if converged:
                    self.convergence_time = conv_time
                    logger.info(f"Convergence detected at {conv_time:.2f}s")

        # Return final statistics
        return self._collect_statistics()

    def run_monitor_interval(self, current_time: float) -> Dict:
        """Execute one monitor interval with improved calculations"""
        mi_duration = self.monitor_interval_ms / 1000.0

        # Generate rates to test
        rates_to_test = self._generate_test_rates()

        # Test each rate
        metrics_list = []
        for rate in rates_to_test:
            metrics = self._send_at_rate(rate, mi_duration / len(rates_to_test), current_time)
            metrics_list.append(metrics)

        # Compute utilities using IMPROVED formula
        utilities = []
        for metrics in metrics_list:
            utility = self._calculate_utility_improved(
                metrics['throughput'],
                metrics['latency'],
                metrics['loss']
            )
            utilities.append(utility)

        # Compute gradient
        gradient = self._compute_gradient(rates_to_test, utilities)

        # Update rate with momentum
        self.velocity = self.momentum * self.velocity + self.learning_rate * gradient
        new_rate = self.current_rate + self.velocity

        # Clip to bounds
        new_rate = np.clip(new_rate, self.rate_min, self.rate_max)

        # Record metrics
        avg_metrics = self._average_metrics(metrics_list)
        self._append_bounded(self.rate_history, self.current_rate)
        self._append_bounded(self.throughput_history, avg_metrics['throughput'])
        self._append_bounded(self.latency_history, avg_metrics['latency'])
        self._append_bounded(self.loss_history, avg_metrics['loss'])  # Cumulative loss
        self._append_bounded(self.utility_history, np.mean(utilities))
        self._append_bounded(self.time_history, current_time)
        self._append_bounded(self.gradient_history, gradient)

        # Update state
        old_rate = self.current_rate
        self.current_rate = new_rate
        self.iteration += 1

        logger.debug(
            f"MI {self.iteration}: rate {old_rate:.2f}->{new_rate:.2f}, "
            f"gradient={gradient:.4f}, utility={np.mean(utilities):.3f}, "
            f"loss={avg_metrics['loss']:.4f}"
        )

        return {
            'rate': new_rate,
            'metrics': avg_metrics,
            'utility': np.mean(utilities),
            'gradient': gradient
        }

    def _calculate_utility_improved(self, throughput: float, latency: float, loss: float) -> float:
        """
        FIX 2: Proper PCC Vivace utility calculation

        Formula: U = T - λ·T·l - α_l·L
        Where:
        - T = throughput (Mbps)
        - λ = loss coefficient (penalty weight, typically 1-10)
        - l = loss rate
        - α_l = latency weight
        """
        # Get weights from config
        alpha_t = self.config.utilities.bulk_throughput_weight  # Throughput weight
        lambda_loss = min(self.config.utilities.bulk_loss_weight / 10.0, 1.0)  # Scale loss penalty
        alpha_l = self.config.utilities.bulk_latency_weight  # Latency weight

        # Utility: U = α_t·T - λ·T·l - α_l·L
        # Simplified formula that avoids negative utilities
        throughput_component = alpha_t * throughput
        loss_penalty = lambda_loss * throughput * loss
        latency_penalty = alpha_l * latency

        utility = throughput_component - loss_penalty - latency_penalty

        # Clamp to reasonable range to avoid extreme values
        utility = max(-100, min(100, utility))

        logger.debug(
            f"Utility: {utility:.3f} = {throughput_component:.2f} - {loss_penalty:.2f} - {latency_penalty:.2f}"
        )

        return utility

    def _generate_test_rates(self) -> List[float]:
        """Generate rates to test in this MI"""
        if self.rate_steps == 3:
            delta = self.current_rate * self.exploration_factor
            rates = [
                max(self.rate_min, self.current_rate - delta),
                self.current_rate,
                min(self.rate_max, self.current_rate + delta)
            ]
        else:
            delta = self.current_rate * self.exploration_factor
            rates = np.linspace(
                max(self.rate_min, self.current_rate - delta),
                min(self.rate_max, self.current_rate + delta),
                self.rate_steps
            ).tolist()

        return rates

    def _send_at_rate(self, rate: float, duration: float, current_time: float) -> Dict:
        """Send packets at specified rate and measure metrics"""
        packet_size = 1500  # bytes
        bits_per_packet = packet_size * 8
        rate_bps = rate * 1e6

        # Calculate packets to send
        packets_to_send = int((rate_bps * duration) / bits_per_packet)
        if packets_to_send <= 0:
            packets_to_send = 1

        # Send packets
        inter_packet_time = duration / packets_to_send
        packets_sent_this_mi = 0
        packets_dropped_this_mi = 0
        rtt_samples = []

        t = 0.0
        while t < duration and packets_sent_this_mi < packets_to_send:
            packet = self.network.send_packet(packet_size, current_time + t)

            if packet.dropped:
                packets_dropped_this_mi += 1
                self.cumulative_packets_dropped += 1
            else:
                packets_sent_this_mi += 1
                rtt = self.network.get_rtt()
                rtt_samples.append(rtt)

            self.cumulative_packets_sent += 1
            t += inter_packet_time

        # Process network queue
        self.network.process_queue(duration)

        # Get network metrics
        network_metrics = self.network.get_metrics(duration)
        throughput = network_metrics.get('throughput', 0.0)

        # FIX 1: Use cumulative loss rate, not per-MI loss rate
        if self.cumulative_packets_sent > 0:
            cumulative_loss = self.cumulative_packets_dropped / self.cumulative_packets_sent
        else:
            cumulative_loss = 0.0

        # Average latency
        if rtt_samples:
            latency = np.mean(rtt_samples)
        else:
            latency = self.network.delay_ms * 2

        logger.debug(
            f"MI send: rate={rate:.2f} Mbps, throughput={throughput:.2f} Mbps, "
            f"latency={latency:.2f} ms, cumulative_loss={cumulative_loss:.4f}"
        )

        return {
            'throughput': throughput,
            'latency': latency,
            'loss': cumulative_loss,  # Use cumulative loss
            'packets_sent': packets_sent_this_mi,
            'packets_dropped': packets_dropped_this_mi
        }

    def _compute_gradient(self, rates: List[float], utilities: List[float]) -> float:
        """Compute utility gradient using finite differences"""
        if len(rates) < 2 or len(utilities) < 2:
            return 0.0

        # Use highest and lowest rate
        max_idx = np.argmax(rates)
        min_idx = np.argmin(rates)

        rate_diff = rates[max_idx] - rates[min_idx]
        utility_diff = utilities[max_idx] - utilities[min_idx]

        if abs(rate_diff) < 1e-6:
            return 0.0

        gradient = utility_diff / rate_diff
        return gradient

    def _check_convergence(self) -> Tuple[bool, float]:
        """
        FIX 3: Detect convergence based on:
        1. Rate stability (low variance)
        2. Gradient magnitude becoming small
        """
        if len(self.rate_history) < 20:
            return False, float('inf')

        # Check rate stability (last 20 MIs)
        recent_rates = self.rate_history[-20:]
        rate_mean = np.mean(recent_rates)
        rate_std = np.std(recent_rates)

        # Check if rate variance is less than 5% of mean
        rate_cv = rate_std / rate_mean if rate_mean > 0 else float('inf')

        # Check gradient magnitude
        recent_gradients = self.gradient_history[-10:]
        avg_gradient = np.mean(np.abs(recent_gradients))

        # Convergence criteria
        rate_converged = rate_cv < 0.05  # 5% coefficient of variation
        gradient_converged = avg_gradient < 0.01  # Small gradient

        if rate_converged and gradient_converged:
            convergence_time = self.time_history[-1] if self.time_history else 0.0
            logger.info(
                f"Convergence detected: rate_cv={rate_cv:.3f}, avg_gradient={avg_gradient:.4f}"
            )
            return True, convergence_time

        return False, float('inf')

    def _average_metrics(self, metrics_list: List[Dict]) -> Dict:
        """Average metrics across all tested rates"""
        if not metrics_list:
            return {'throughput': 0.0, 'latency': 0.0, 'loss': 0.0}

        avg_throughput = np.mean([m['throughput'] for m in metrics_list])
        avg_latency = np.mean([m['latency'] for m in metrics_list])
        avg_loss = np.mean([m['loss'] for m in metrics_list])

        return {
            'throughput': avg_throughput,
            'latency': avg_latency,
            'loss': avg_loss
        }

    def _append_bounded(self, history: List, value: float):
        """Append value to history with length limit"""
        history.append(value)
        if len(history) > self.max_history_length:
            history.pop(0)

    def _collect_statistics(self) -> Dict:
        """Collect final statistics"""
        if not self.throughput_history:
            return {'error': 'No data collected'}

        return {
            'avg_throughput': float(np.mean(self.throughput_history)),
            'avg_latency': float(np.mean(self.latency_history)),
            'loss_rate': float(np.mean(self.loss_history)),
            'avg_utility': float(np.mean(self.utility_history)),
            'convergence_time_seconds': float(self.convergence_time) if self.convergence_time else None,
            'final_rate': float(self.current_rate),
            'total_iterations': int(self.iteration),
            'cumulative_loss': float(
                self.cumulative_packets_dropped / self.cumulative_packets_sent
                if self.cumulative_packets_sent > 0 else 0.0
            )
        }
