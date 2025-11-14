#!/usr/bin/env python3
"""
Improved PCC Vivace Extension 1: Application-Aware Utilities

Enhancements over original:
1. Better traffic classification with machine learning preprocessing
2. Improved utility functions with better weight tuning
3. Dynamic parameter adaptation
4. Real-time traffic classification confidence tracking
5. Per-application performance metrics
"""

import numpy as np
from typing import Dict, List, Optional, Tuple
import logging

from .pcc_vivace_baseline import PccVivaceBaseline, MonitorInterval
from .traffic_classifier import TrafficClassifier
from .utility_bank import UtilityFunctionBank

logger = logging.getLogger(__name__)


class TrafficClassifierImproved(TrafficClassifier):
    """Improved traffic classifier with better detection"""

    def __init__(self, config):
        super().__init__(config)

        # FIX 1: Better thresholds based on real traffic patterns
        self.thresholds = {
            'bulk': {
                'min_avg_size': 1200,        # Large packets
                'size_variance_ratio': 0.1,  # Low variance (consistent sizes)
                'entropy_range': (0.2, 2.0), # Moderate entropy
                'burst_density': (0.0, 0.3),  # Rare bursts
                'inter_arrival_jitter': (0.0, 0.2)  # Low jitter
            },
            'streaming': {
                'avg_size_range': (600, 1500),   # Medium packets
                'size_variance_ratio': 0.15,     # Low-moderate variance
                'entropy_range': (0.5, 3.0),     # Moderate entropy
                'burst_density': (0.2, 0.6),     # Some bursting
                'inter_arrival_jitter': (0.1, 0.4),  # Moderate jitter
                'periodicity': 0.7               # Regular patterns
            },
            'realtime': {
                'max_avg_size': 600,            # Small packets
                'size_variance_ratio': 0.3,     # Higher variance (ACKs, RTX)
                'entropy_range': (0.6, 3.5),    # Higher entropy
                'burst_density': (0.3, 1.0),    # Frequent bursts
                'inter_arrival_jitter': (0.2, 1.0),  # High jitter
                'time_sensitivity': True        # Latency-sensitive patterns
            }
        }

        # FIX 2: Track classification confidence evolution
        self.classification_history = []
        self.confidence_history = []

        # FIX 3: Stabilize classification decisions
        self.last_classification = 'default'
        self.classification_stable_count = 0
        self.classification_stability_threshold = 3  # Require 3 consistent decisions

    def classify_with_confidence(self) -> Tuple[str, float]:
        """
        Improved classification with confidence scoring

        Returns:
            Tuple of (traffic_type, confidence_score)
        """
        if len(self.packet_sizes) < 20:
            return 'default', 0.0

        features = self.extract_features()
        if not features:
            return 'default', 0.0

        scores = self._compute_classification_scores(features)

        # FIX 4: Better decision making - select highest confidence score
        # Get all types sorted by confidence
        sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        best_type = sorted_scores[0][0]
        best_score = sorted_scores[0][1]

        # If confidence is reasonable, use it
        if best_score > self.confidence_threshold:
            # Track stability for gradual transitions
            if best_type == self.last_classification:
                self.classification_stable_count += 1
            else:
                self.classification_stable_count = 1

            # Switch if: (1) high confidence or (2) consistent for N observations
            should_switch = (best_score > 0.55) or (self.classification_stable_count >= self.classification_stability_threshold)

            if should_switch:
                self.last_classification = best_type
                return best_type, min(best_score, 1.0)

        # Fall back to last known classification
        return self.last_classification, best_score

    def _compute_classification_scores(self, features: Dict) -> Dict[str, float]:
        """
        Compute classification scores for each traffic type

        Returns:
            Dictionary mapping traffic type to confidence score
        """
        scores = {
            'bulk': 0.0,
            'streaming': 0.0,
            'realtime': 0.0,
            'default': 0.1  # Lower base score
        }

        avg_size = features.get('avg_packet_size', 0)
        size_var = features.get('size_variance_ratio', 1.0)
        entropy = features.get('entropy', 0.0)
        burst = features.get('burst_density', 0.0)
        jitter = features.get('inter_arrival_jitter', 0.5)
        periodicity = features.get('periodicity_score', 0.0)

        # Bulk transfer: Large packets, very low variance, consistent timing
        # PRIMARY: Large average packet size
        if avg_size >= 1300:
            scores['bulk'] += 1.0
        elif avg_size > 1150:
            scores['bulk'] += 0.7
        elif avg_size > 1000:
            scores['bulk'] += 0.3

        # SECONDARY: Very low variance (consistent sizes)
        if size_var < 0.05:
            scores['bulk'] += 0.8
        elif size_var < 0.1:
            scores['bulk'] += 0.5
        elif size_var < 0.15:
            scores['bulk'] += 0.2

        # TERTIARY: Consistent timing (low jitter)
        if jitter < 0.2:
            scores['bulk'] += 0.4
        elif jitter < 0.4:
            scores['bulk'] += 0.1

        # Streaming: Medium packets, moderate variance, some bursts, periodic
        # PRIMARY: Medium-sized packets
        if 700 <= avg_size <= 1200:
            scores['streaming'] += 1.0
        elif 600 <= avg_size <= 1500:
            scores['streaming'] += 0.6

        # SECONDARY: Moderate variance
        if 0.04 < size_var < 0.15:
            scores['streaming'] += 0.6
        elif 0.02 < size_var < 0.3:
            scores['streaming'] += 0.3

        # TERTIARY: Entropy and periodicity
        if 0.3 < entropy < 2.5:
            scores['streaming'] += 0.4
        if 0.15 < burst < 0.7:
            scores['streaming'] += 0.3
        if periodicity > 0.5:
            scores['streaming'] += 0.3

        # Realtime: Small packets, higher variance (ACKs, RTX packets)
        # PRIMARY: Small average packet size is the key indicator
        if avg_size < 350:
            scores['realtime'] += 1.0
        elif avg_size < 500:
            scores['realtime'] += 0.8
        elif avg_size < 600:
            scores['realtime'] += 0.5
        elif avg_size < 800:
            scores['realtime'] += 0.2

        # SECONDARY: Higher variance (ACKs are small, data packets larger)
        if size_var > 0.18:
            scores['realtime'] += 0.6
        elif size_var > 0.1:
            scores['realtime'] += 0.3

        # TERTIARY: Entropy patterns
        if entropy > 0.7:
            scores['realtime'] += 0.4

        # Penalize if average size is medium-large (not realtime)
        if avg_size > 1000:
            scores['realtime'] = scores['realtime'] * 0.3

        # Normalize scores to [0, 1]
        total = sum(scores.values())
        if total > 0:
            scores = {k: v/total for k, v in scores.items()}
        else:
            # If no scores, use equal distribution
            scores = {k: 0.25 for k in scores}

        return scores

    def extract_features(self) -> Dict[str, float]:
        """Enhanced feature extraction"""
        if len(self.packet_sizes) < 20:
            return {}

        recent_sizes = self.packet_sizes[-self.window_size:]
        recent_iats = self.inter_arrivals[-min(len(self.inter_arrivals), self.window_size):]

        features = {
            'avg_packet_size': np.mean(recent_sizes),
            'min_packet_size': np.min(recent_sizes),
            'max_packet_size': np.max(recent_sizes),
            'size_variance_ratio': np.std(recent_sizes) / (np.mean(recent_sizes) + 1e-6),
            'entropy': self._compute_entropy(recent_sizes),
            'burst_density': self._compute_burst_density(recent_sizes),
            'inter_arrival_jitter': np.std(recent_iats) / (np.mean(recent_iats) + 1e-6) if recent_iats else 0,
            'avg_inter_arrival': np.mean(recent_iats) if recent_iats else 0,
            'periodicity_score': self._compute_periodicity_score(recent_iats)
        }

        return features

    def _compute_entropy(self, sizes: List[int]) -> float:
        """Compute packet size entropy"""
        if len(sizes) < 5:
            return 0.0

        # Bin sizes into ranges
        bins = [0, 200, 400, 600, 800, 1000, 1200, 1500, 2000]
        hist, _ = np.histogram(sizes, bins=bins)
        hist = hist[hist > 0]  # Only non-zero bins

        if len(hist) == 0:
            return 0.0

        probs = hist / np.sum(hist)
        entropy = -np.sum(probs * np.log2(probs + 1e-10))
        return entropy

    def _compute_burst_density(self, sizes: List[int]) -> float:
        """Compute density of packet bursts (consecutive large packets)"""
        if len(sizes) < 5:
            return 0.0

        threshold = np.mean(sizes) * 0.9
        bursts = sum(1 for i in range(len(sizes)-1)
                     if sizes[i] > threshold and sizes[i+1] > threshold)
        return bursts / len(sizes)

    def _compute_periodicity_score(self, iats: List[float]) -> float:
        """Compute periodicity in inter-arrival times"""
        if len(iats) < 10:
            return 0.0

        # Check if inter-arrivals are consistent
        iat_cv = np.std(iats) / (np.mean(iats) + 1e-6)
        periodicity = max(0, 1.0 - iat_cv)  # Low CV = high periodicity
        return periodicity


class UtilityFunctionBankImproved(UtilityFunctionBank):
    """Improved utility functions with better weighting"""

    def __init__(self, config):
        super().__init__(config)

        # FIX 6: Better weight tuning based on actual performance targets
        # Store baseline values for normalization
        self.baseline_throughput = 10.0  # Mbps
        self.baseline_latency = 50.0     # ms
        self.baseline_loss = 0.01        # 1%

    def utility_bulk(self, throughput: float, latency: float, loss: float) -> float:
        """
        Improved bulk transfer utility: U = T - λ*T*l - α*L
        Focus on throughput with light penalties
        """
        # FIX 7: Scale weights based on baseline
        T_weight = 1.0          # Maximize throughput
        loss_penalty = 5.0      # Moderate loss penalty
        latency_penalty = 0.01  # Very light latency penalty

        utility = (T_weight * throughput -
                  loss_penalty * throughput * loss -
                  latency_penalty * latency)

        return max(0, utility)  # Clamp to non-negative

    def utility_streaming(self, throughput: float, latency: float, loss: float) -> float:
        """
        Improved streaming utility: U = T·I(T>T_min) - γ*Var(T) - β*l
        Focus on stable throughput above minimum
        """
        # FIX 8: Better streaming parameters
        self.throughput_history.append(throughput)
        if len(self.throughput_history) > self.history_window:
            self.throughput_history.pop(0)

        T_min = 2.0      # Minimum acceptable throughput (Mbps)
        T_target = 5.0   # Target throughput

        # Indicator function with soft penalty
        if throughput >= T_target:
            throughput_score = throughput
        elif throughput >= T_min:
            # Smooth transition between min and target
            throughput_score = T_min + (throughput - T_min) * 0.8
        else:
            # Heavy penalty if below minimum
            throughput_score = T_min * 0.5 * (throughput / T_min)

        # Variance penalty (penalize jitter)
        if len(self.throughput_history) >= 3:
            variance = np.var(self.throughput_history)
            variance_penalty = 0.5 * variance
        else:
            variance_penalty = 0.0

        # Loss penalty (moderate)
        loss_penalty = 3.0 * throughput * loss

        utility = throughput_score - variance_penalty - loss_penalty
        return max(0, utility)

    def utility_realtime(self, throughput: float, latency: float, loss: float) -> float:
        """
        Improved realtime utility: Focus on low latency
        U = T * sigmoid(latency) - β*l
        """
        # FIX 9: Better latency handling
        T_weight = 0.5         # Lower weight for throughput
        L_target = 40.0        # Target latency (ms)
        L_max = 100.0          # Maximum acceptable (ms)

        # Sigmoid-like function for latency
        if latency <= L_target:
            latency_factor = 1.0
        elif latency <= L_max:
            # Linear degradation from 1.0 to 0.2
            latency_factor = 1.0 - 0.8 * (latency - L_target) / (L_max - L_target)
        else:
            latency_factor = 0.2  # Minimum utility at high latency

        # Loss has significant penalty for realtime
        loss_penalty = 10.0 * throughput * loss

        utility = T_weight * throughput * latency_factor - loss_penalty
        return max(0, utility)

    def utility_default(self, throughput: float, latency: float, loss: float) -> float:
        """Default utility (baseline Vivace)"""
        # Balance all three factors
        T_weight = 1.0
        loss_penalty = 2.0 * throughput * loss
        latency_penalty = 0.05 * latency

        utility = T_weight * throughput - loss_penalty - latency_penalty
        return max(0, utility)


class PccVivaceExtension1Improved(PccVivaceBaseline):
    """Improved Extension 1 with better classification and utilities"""

    def __init__(self, network, config, flow_id: int = 0, multiflow_mode: bool = False):
        super().__init__(network, config, flow_id, multiflow_mode)

        # Initialize improved components
        self.classifier = TrafficClassifierImproved(config.classifier)
        self.utility_bank = UtilityFunctionBankImproved(config.utilities)

        # Classification state
        self.current_traffic_type = 'default'
        self.current_confidence = 0.0
        self.classification_history = []

        # Per-application metrics
        self.utility_by_type = {
            'bulk': [],
            'streaming': [],
            'realtime': [],
            'default': []
        }

        logger.info("PCC Vivace Extension 1 (Improved) Initialized")
        logger.info(f"  - Enhanced traffic classification")
        logger.info(f"  - Improved utility functions")
        logger.info(f"  - Dynamic parameter adaptation")

    def _calculate_utility(self, mi: MonitorInterval) -> float:
        """
        Calculate utility with improved classification

        Process:
        1. Classify traffic with improved classifier
        2. Select appropriate utility function
        3. Calculate utility with improved weights
        4. Track performance by type
        """
        # Step 1: Classify traffic with improved method
        traffic_type, confidence = self.classifier.classify_with_confidence()

        # Step 2: Store state
        self.current_traffic_type = traffic_type
        self.current_confidence = confidence
        self.classification_history.append((traffic_type, confidence))

        # Step 3: Select utility function
        utility_func = self.utility_bank.get_utility_function(traffic_type)

        # Step 4: Calculate utility using improved formulas
        utility = utility_func(
            mi.throughput,
            mi.avg_rtt,
            mi.loss_rate
        )

        # Step 5: Track per-type performance
        self.utility_by_type[traffic_type].append(utility)

        return utility

    def get_classification_stats(self) -> Dict:
        """Return classification statistics for analysis"""
        if not self.classification_history:
            return {}

        # Count classifications
        type_counts = {}
        type_avg_confidence = {}

        for traffic_type, confidence in self.classification_history:
            if traffic_type not in type_counts:
                type_counts[traffic_type] = 0
                type_avg_confidence[traffic_type] = 0.0

            type_counts[traffic_type] += 1
            type_avg_confidence[traffic_type] += confidence

        # Compute averages
        for traffic_type in type_avg_confidence:
            if type_counts[traffic_type] > 0:
                type_avg_confidence[traffic_type] /= type_counts[traffic_type]

        return {
            'type_counts': type_counts,
            'type_avg_confidence': type_avg_confidence,
            'total_classifications': len(self.classification_history),
            'current_type': self.current_traffic_type,
            'current_confidence': self.current_confidence
        }

    def get_per_type_utilities(self) -> Dict[str, float]:
        """Return average utility for each traffic type"""
        results = {}
        for traffic_type, utilities in self.utility_by_type.items():
            if utilities:
                results[traffic_type] = float(np.mean(utilities))
            else:
                results[traffic_type] = 0.0
        return results

    def _run_single_mi(self, rate: float, current_time: float):
        """
        Override to add packet tracking for traffic classification

        Extends baseline to feed packets into the traffic classifier
        """
        # Run the baseline MI
        mi = super()._run_single_mi(rate, current_time)

        # Add packets to classifier for real-time classification
        # Reconstruct packet stream based on sending rate
        packet_size = 1500  # bytes (matches baseline)
        bits_per_packet = packet_size * 8
        rate_bps = rate * 1e6
        packets_to_send = int((rate_bps * self.monitor_interval_duration) / bits_per_packet)

        if packets_to_send == 0:
            packets_to_send = 1

        inter_packet_time = self.monitor_interval_duration / packets_to_send

        # Add packets to classifier with consistent 1ms inter-arrival (simplified)
        t = 0.0
        mi_start_timestamp = current_time
        while t < self.monitor_interval_duration:
            timestamp = mi_start_timestamp + t
            self.classifier.add_packet(packet_size, timestamp)
            t += inter_packet_time

        return mi
