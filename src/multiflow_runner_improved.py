#!/usr/bin/env python3
"""
Improved Multi-Flow Runner for PCC Vivace
Fixes: Actual fairness measurement, convergence tracking, per-flow metrics
"""
import numpy as np
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class FlowMetrics:
    """Metrics for a single flow"""
    flow_id: int
    algorithm: str
    sending_rate: float  # Mbps
    throughput: float  # Mbps
    avg_latency: float  # ms
    loss_rate: float
    utility: float
    packets_sent: int
    packets_acked: int
    packets_lost: int


def jains_fairness_index(values: List[float]) -> float:
    """Calculate Jain's Fairness Index"""
    if not values or len(values) == 0:
        return 0.0

    n = len(values)
    sum_x = sum(values)
    sum_x_sq = sum(x**2 for x in values)

    if sum_x_sq == 0:
        return 0.0

    jfi = (sum_x ** 2) / (n * sum_x_sq)
    return max(0.0, min(1.0, jfi))  # Clamp to [0, 1]


class MultiFlowRunnerImproved:
    """
    Improved multi-flow runner with:
    1. Actual fairness measurement over time
    2. Per-flow convergence tracking
    3. Fair allocation verification
    """

    def __init__(self, network, config):
        """Initialize multi-flow runner"""
        self.network = network
        self.config = config
        self.flows = []

        # FIX: Track fairness evolution over time
        self.fairness_history = []
        self.time_history = []
        self.per_flow_throughputs = {}  # flow_id -> throughput_history

        logger.info("Improved multi-flow runner initialized")

    def create_flows(self, flow_class, num_flows: int) -> List:
        """Create multiple flow instances"""
        self.flows = []
        for flow_id in range(num_flows):
            # Create separate network instance per flow (shared bottleneck)
            flow = flow_class(self.network, self.config, flow_id=flow_id, multiflow_mode=True)
            self.flows.append(flow)
            self.per_flow_throughputs[flow_id] = []

        logger.info(f"Created {num_flows} flows of class {flow_class.__name__}")
        return self.flows

    def run(self, flows: List, duration: float) -> Dict:
        """
        Run multiple flows for specified duration

        FIX: Measure fairness over time instead of at single point
        """
        start_time = 0.0
        current_time = start_time
        mi_duration = self.config.vivace.monitor_interval_ms / 1000.0

        logger.info(f"Starting {len(flows)} flows for {duration}s")

        convergence_times = {}
        convergence_time_overall = None

        while current_time < duration:
            # Run one MI for each flow (round-robin)
            for flow in flows:
                mi_result = flow.run_monitor_interval(current_time)

            # FIX: Collect per-flow throughputs for fairness calculation
            throughputs_now = []
            for flow in flows:
                if flow.throughput_history:
                    throughput = flow.throughput_history[-1]
                else:
                    throughput = 0.0
                throughputs_now.append(throughput)
                self.per_flow_throughputs[flow.flow_id].append(throughput)

            # Calculate fairness at this point
            jfi = jains_fairness_index(throughputs_now)
            self.fairness_history.append(jfi)
            self.time_history.append(current_time)

            # FIX: Check per-flow convergence
            for flow in flows:
                if flow.flow_id not in convergence_times and hasattr(flow, 'convergence_time'):
                    if flow.convergence_time is not None:
                        convergence_times[flow.flow_id] = flow.convergence_time

            # Check overall convergence (all flows converged AND high fairness)
            if len(convergence_times) == len(flows) and not convergence_time_overall:
                if jfi >= 0.95:  # Near-perfect fairness
                    convergence_time_overall = current_time
                    logger.info(
                        f"Overall convergence at {current_time:.2f}s with JFI={jfi:.3f}"
                    )

            # Log progress
            if int(current_time) % 10 == 0:
                logger.debug(
                    f"Time {current_time:.1f}s: JFI={jfi:.3f}, "
                    f"throughputs={[f'{t:.2f}' for t in throughputs_now]}"
                )

            current_time += mi_duration

        # Collect results
        return self._collect_results(flows, convergence_time_overall)

    def _collect_results(self, flows: List, convergence_time: Optional[float]) -> Dict:
        """
        Collect comprehensive multi-flow results

        FIX: Include fairness evolution, convergence point, per-flow metrics
        """
        # Per-flow metrics
        per_flow_stats = {}
        aggregate_throughput = 0.0

        for flow in flows:
            stats = flow._collect_statistics() if hasattr(flow, '_collect_statistics') else {}
            per_flow_stats[flow.flow_id] = {
                'throughput': stats.get('avg_throughput', 0.0),
                'latency': stats.get('avg_latency', 0.0),
                'loss_rate': stats.get('loss_rate', 0.0),
                'utility': stats.get('avg_utility', 0.0),
                'throughput_history': self.per_flow_throughputs.get(flow.flow_id, [])
            }
            aggregate_throughput += stats.get('avg_throughput', 0.0)

        # Fairness statistics
        final_jfi = self.fairness_history[-1] if self.fairness_history else 0.0
        max_jfi = max(self.fairness_history) if self.fairness_history else 0.0
        min_jfi = min(self.fairness_history) if self.fairness_history else 0.0

        # Find convergence point (if not already found)
        if not convergence_time:
            for t, jfi in zip(self.time_history, self.fairness_history):
                if jfi >= 0.95:
                    convergence_time = t
                    break

        results = {
            'num_flows': len(flows),
            'duration': self.config.experiment.duration,
            'aggregate_throughput': float(aggregate_throughput),
            'per_flow_stats': per_flow_stats,
            'fairness_index': float(final_jfi),
            'max_fairness_index': float(max_jfi),
            'min_fairness_index': float(min_jfi),
            'convergence_time_seconds': float(convergence_time) if convergence_time else None,
            'fairness_history': [float(x) for x in self.fairness_history],
            'time_history': [float(x) for x in self.time_history]
        }

        logger.info(
            f"Results: Aggregate throughput={aggregate_throughput:.2f} Mbps, "
            f"Final JFI={final_jfi:.3f}, Convergence at {convergence_time:.1f}s"
        )

        return results

    def calculate_fairness_metrics(self) -> Dict:
        """Calculate comprehensive fairness metrics"""
        if not self.fairness_history:
            return {}

        return {
            'final_jfi': float(self.fairness_history[-1]),
            'max_jfi': float(max(self.fairness_history)),
            'min_jfi': float(min(self.fairness_history)),
            'avg_jfi': float(np.mean(self.fairness_history)),
            'jfi_std': float(np.std(self.fairness_history)),
            'convergence_achieved': max(self.fairness_history) >= 0.95
        }

    def get_per_flow_metrics(self, flow_id: int) -> Dict:
        """Get metrics for specific flow"""
        if flow_id not in self.per_flow_throughputs:
            return {}

        throughput_history = self.per_flow_throughputs[flow_id]
        if not throughput_history:
            return {}

        return {
            'flow_id': flow_id,
            'avg_throughput': float(np.mean(throughput_history)),
            'throughput_std': float(np.std(throughput_history)),
            'final_throughput': float(throughput_history[-1]),
            'throughput_history': [float(x) for x in throughput_history]
        }

    def get_fairness_evolution(self) -> Dict:
        """Get fairness metrics over time"""
        return {
            'time': [float(x) for x in self.time_history],
            'fairness_index': [float(x) for x in self.fairness_history],
            'num_samples': len(self.fairness_history)
        }
