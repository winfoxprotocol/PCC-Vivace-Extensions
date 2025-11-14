"""
Traffic Classification Module
Classifies network traffic into: bulk, streaming, real-time, or default
"""
import numpy as np
from typing import List, Tuple, Dict
from collections import Counter
import logging

logger = logging.getLogger(__name__)


class TrafficClassifier:
    """
    Classifies traffic based on packet-level features:
    - Packet size distribution
    - Inter-arrival time patterns
    - Entropy measures
    - Burst characteristics
    """
    
    def __init__(self, config):
        """
        Initialize traffic classifier
        
        Args:
            config: ClassifierConfig object
        """
        self.window_size = config.window_size
        self.confidence_threshold = config.confidence_threshold
        self.feature_set = config.feature_set
        self.enabled = config.enabled
        
        # Feature history
        self.packet_sizes = []
        self.inter_arrivals = []
        self.timestamps = []
        
        # Classification thresholds (tuned heuristics)
        self.thresholds = {
            'bulk': {
                'min_packet_size': 1200,
                'max_size_variance': 200,
                'max_burst_ratio': 0.3,
                'max_entropy': 3.0
            },
            'streaming': {
                'min_packet_size': 400,      # Lower to avoid misclassification
                'max_packet_size': 1500,
                'max_size_variance': 400,    # More lenient
                'min_burst_ratio': 0.0,
                'max_burst_ratio': 0.9,      # Even higher to avoid conflict with realtime
                'min_entropy': 0.2
            },
            'realtime': {
                'max_packet_size': 350,      # Stricter packet size for realtime detection
                'min_burst_ratio': 0.3,      # Even lower threshold for better detection
                'min_entropy': 0.2           # Very lenient entropy
            }
        }
        
        logger.info(f"Traffic classifier initialized (window={self.window_size})")
    
    def add_packet(self, size: int, timestamp: float):
        """
        Add packet observation
        
        Args:
            size: Packet size in bytes
            timestamp: Packet timestamp in seconds
        """
        self.packet_sizes.append(size)
        self.timestamps.append(timestamp)
        
        if len(self.timestamps) > 1:
            iat = timestamp - self.timestamps[-2]
            self.inter_arrivals.append(iat)
        
        # Keep only recent history (bounded to prevent memory leaks)
        if len(self.packet_sizes) > self.window_size:
            self.packet_sizes = self.packet_sizes[-self.window_size:]
            self.timestamps = self.timestamps[-self.window_size:]
            # Inter-arrivals has one less element
            if len(self.inter_arrivals) > self.window_size - 1:
                self.inter_arrivals = self.inter_arrivals[-(self.window_size - 1):]
    
    def extract_features(self) -> Dict[str, float]:
        """
        Enhanced feature extraction with improved metrics

        Returns:
            Dictionary of features
        """
        if len(self.packet_sizes) < 20:
            return {}

        # Take last window_size packets
        recent_sizes = self.packet_sizes[-self.window_size:]
        recent_iats = self.inter_arrivals[-min(len(self.inter_arrivals), self.window_size):]

        features = {}

        # Packet size features
        if 'packet_size' in self.feature_set:
            features['avg_packet_size'] = np.mean(recent_sizes)
            features['std_packet_size'] = np.std(recent_sizes)
            features['median_packet_size'] = np.median(recent_sizes)
            features['max_packet_size'] = np.max(recent_sizes)
            features['min_packet_size'] = np.min(recent_sizes)
            # IMPROVEMENT: Add size variance ratio (normalized by mean)
            features['size_variance_ratio'] = np.std(recent_sizes) / (np.mean(recent_sizes) + 1e-6)

        # Inter-arrival time features
        if 'inter_arrival' in self.feature_set and len(recent_iats) > 0:
            features['avg_inter_arrival'] = np.mean(recent_iats)
            features['std_inter_arrival'] = np.std(recent_iats)
            features['cv_inter_arrival'] = (
                features['std_inter_arrival'] / features['avg_inter_arrival']
                if features['avg_inter_arrival'] > 0 else 0
            )
            # IMPROVEMENT: Add inter-arrival jitter (normalized)
            features['inter_arrival_jitter'] = np.std(recent_iats) / (np.mean(recent_iats) + 1e-6) if recent_iats else 0

        # Entropy of packet size distribution
        if 'entropy' in self.feature_set:
            features['packet_size_entropy'] = self._compute_entropy(recent_sizes)
            # IMPROVEMENT: Also store as 'entropy' for compatibility
            features['entropy'] = features['packet_size_entropy']

        # Burst detection
        if 'burst_ratio' in self.feature_set and len(recent_iats) > 0:
            features['burst_ratio'] = self._detect_bursts(recent_iats)
            # IMPROVEMENT: Also store as 'burst_density' for compatibility
            features['burst_density'] = self._compute_burst_density(recent_sizes)

        # IMPROVEMENT: Add periodicity score
        if len(recent_iats) > 10:
            features['periodicity_score'] = self._compute_periodicity_score(recent_iats)

        return features
    
    def _compute_entropy(self, sizes: List[int], bins: int = None) -> float:
        """
        Compute entropy of packet size distribution
        Higher entropy = more variable sizes

        Args:
            sizes: List of packet sizes
            bins: Number of histogram bins (auto-scaled if None)

        Returns:
            Entropy value
        """
        if len(sizes) < 5:
            return 0.0

        # Auto-scale bins based on data range and sample size
        if bins is None:
            data_range = max(sizes) - min(sizes)
            # Use Sturges' rule as a base: bins = 1 + log2(n)
            # but scale down for small ranges relative to values
            sturges_bins = int(1 + np.log2(len(sizes)))
            # Scale by data range - fewer bins for small ranges
            if data_range < 100:
                bins = max(5, sturges_bins // 2)
            else:
                bins = sturges_bins

        hist, _ = np.histogram(sizes, bins=bins)
        # Use lighter smoothing to avoid artificially inflating entropy
        hist = hist + 0.01  # Minimal smoothing instead of add-one
        prob = hist / np.sum(hist)
        # Filter out near-zero probabilities to reduce noise
        prob = prob[prob > 1e-6]
        entropy = -np.sum(prob * np.log2(prob + 1e-10))

        return entropy
    
    def _detect_bursts(self, inter_arrivals: List[float]) -> float:
        """
        Detect bursty traffic patterns

        Args:
            inter_arrivals: List of inter-arrival times

        Returns:
            Burst ratio (0-1, higher = more bursty)
        """
        if len(inter_arrivals) < 5:
            return 0.0

        # Use coefficient of variation as a measure of burstiness
        mean_iat = np.mean(inter_arrivals)
        std_iat = np.std(inter_arrivals)

        if mean_iat == 0:
            return 0.0

        # CV > 0.5 indicates bursty traffic
        cv = std_iat / mean_iat

        # Normalize CV to 0-1 range (CV of 1.0 maps to burst_ratio of ~0.7)
        # For bimodal patterns (alternating burst/gap), CV can be ~1.0
        burst_ratio = min(cv * 0.7, 1.0)

        return burst_ratio

    def _compute_burst_density(self, sizes: List[int]) -> float:
        """IMPROVEMENT: Compute density of packet bursts (consecutive large packets)"""
        if len(sizes) < 5:
            return 0.0

        threshold = np.mean(sizes) * 0.9
        bursts = sum(1 for i in range(len(sizes)-1)
                     if sizes[i] > threshold and sizes[i+1] > threshold)
        return bursts / len(sizes)

    def _compute_periodicity_score(self, iats: List[float]) -> float:
        """IMPROVEMENT: Compute periodicity in inter-arrival times"""
        if len(iats) < 10:
            return 0.0

        # Check if inter-arrivals are consistent
        iat_cv = np.std(iats) / (np.mean(iats) + 1e-6)
        periodicity = max(0, 1.0 - iat_cv)  # Low CV = high periodicity
        return periodicity
    
    def classify(self) -> Tuple[str, float]:
        """
        Classify traffic type based on current features
        
        Returns:
            (traffic_type, confidence) tuple
            traffic_type: 'bulk', 'streaming', 'realtime', or 'default'
            confidence: 0.0 to 1.0
        """
        if not self.enabled:
            return 'default', 1.0
        
        features = self.extract_features()
        
        if not features:
            return 'default', 0.0
        
        # Score each traffic type
        scores = {
            'bulk': self._score_bulk(features),
            'streaming': self._score_streaming(features),
            'realtime': self._score_realtime(features)
        }
        
        # Get best match
        best_type = max(scores, key=scores.get)
        best_score = scores[best_type]
        
        # Require minimum confidence
        if best_score < self.confidence_threshold:
            return 'default', best_score
        
        logger.debug(f"Classified as {best_type} (confidence={best_score:.3f})")
        logger.debug(f"Features: {features}")
        
        return best_type, best_score
    
    def _score_bulk(self, features: Dict[str, float]) -> float:
        """IMPROVED: Score for bulk transfer traffic with multi-factor analysis"""
        score = 0.0

        avg_size = features.get('avg_packet_size', 0)
        size_var = features.get('size_variance_ratio', 1.0)
        entropy = features.get('entropy', 0.0)
        jitter = features.get('inter_arrival_jitter', 0.5)

        # PRIMARY: Large average packet size
        if avg_size >= 1300:
            score += 1.0
        elif avg_size > 1150:
            score += 0.7
        elif avg_size > 1000:
            score += 0.3

        # SECONDARY: Very low variance (consistent sizes)
        if size_var < 0.05:
            score += 0.8
        elif size_var < 0.1:
            score += 0.5
        elif size_var < 0.15:
            score += 0.2

        # TERTIARY: Consistent timing (low jitter)
        if jitter < 0.2:
            score += 0.4
        elif jitter < 0.4:
            score += 0.1

        # Normalize
        return score / 3.0 if score > 0 else 0.0
    
    def _score_streaming(self, features: Dict[str, float]) -> float:
        """IMPROVED: Score for streaming traffic with multi-factor analysis"""
        score = 0.0

        avg_size = features.get('avg_packet_size', 0)
        size_var = features.get('size_variance_ratio', 1.0)
        entropy = features.get('entropy', 0.0)
        burst = features.get('burst_density', 0.0)
        periodicity = features.get('periodicity_score', 0.0)

        # PRIMARY: Medium-sized packets
        if 700 <= avg_size <= 1200:
            score += 1.0
        elif 600 <= avg_size <= 1500:
            score += 0.6

        # SECONDARY: Moderate variance
        if 0.04 < size_var < 0.15:
            score += 0.6
        elif 0.02 < size_var < 0.3:
            score += 0.3

        # TERTIARY: Entropy and periodicity
        if 0.3 < entropy < 2.5:
            score += 0.4
        if 0.15 < burst < 0.7:
            score += 0.3
        if periodicity > 0.5:
            score += 0.3

        # Normalize
        return min(score / 3.0, 1.0) if score > 0 else 0.0
    
    def _score_realtime(self, features: Dict[str, float]) -> float:
        """IMPROVED: Score for realtime traffic with multi-factor analysis"""
        score = 0.0

        avg_size = features.get('avg_packet_size', 1000)
        size_var = features.get('size_variance_ratio', 1.0)
        entropy = features.get('entropy', 0.0)
        burst = features.get('burst_density', 0.0)
        periodicity = features.get('periodicity_score', 0.0)

        # PRIMARY: Small average packet size is the key indicator
        if avg_size < 300:
            score += 2.0
        elif avg_size < 350:
            score += 1.8
        elif avg_size < 500:
            score += 1.4
        elif avg_size < 600:
            score += 0.8
        elif avg_size < 800:
            score += 0.2

        # SECONDARY: Low variance (consistent small packet size) is good
        if size_var < 0.1:
            score += 0.6
        elif size_var < 0.2:
            score += 0.4
        elif size_var > 0.2:
            score += 0.3

        # TERTIARY: Entropy patterns
        if entropy > 0.6:
            score += 0.3
        elif entropy > 0.4:
            score += 0.15
        elif entropy < 0.4:
            # Very low entropy (uniform packets) is OK for realtime
            score += 0.2

        # QUATERNARY: Burst patterns - realtime typically has bursts
        if burst > 0.2:
            score += 0.2

        # Reward good periodicity (but don't penalize absence)
        if periodicity > 0.3:
            score += 0.15

        # Penalize if average size is medium-large (not realtime)
        if avg_size > 1000:
            score = score * 0.1

        # Normalize - higher denominator for better coverage
        return min(score / 2.0, 1.0) if score > 0 else 0.0
    
    def reset(self):
        """Reset classifier state"""
        self.packet_sizes.clear()
        self.inter_arrivals.clear()
        self.timestamps.clear()
        logger.info("Classifier reset")
    
    def get_statistics(self) -> Dict[str, any]:
        """Get classification statistics"""
        features = self.extract_features()
        traffic_type, confidence = self.classify()
        
        return {
            'traffic_type': traffic_type,
            'confidence': confidence,
            'features': features,
            'num_packets': len(self.packet_sizes)
        }
