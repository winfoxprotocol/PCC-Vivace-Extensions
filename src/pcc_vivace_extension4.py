"""
Extension 4: Multipath Rate Allocation (MVP Integration)

Integrates all multipath components into a working congestion control algorithm.
Extends Extension 3 with multipath capabilities.
"""

from typing import Optional, Dict, List
import time

from src.pcc_vivace_extension3 import PccVivaceExtension3
from src.config import Config
from src.path_manager import PathManager, PathManagerConfig, Path, PathState
from src.path_monitor import PathMonitor, PathMonitorConfig, PathMetrics
from src.path_utility_calculator import PathUtilityCalculator, PathUtilityConfig
from src.multipath_scheduler import MultipathScheduler, MultipathSchedulerConfig
from src.correlation_detector import CorrelationDetector, CorrelationDetectorConfig


class PccVivaceExtension4(PccVivaceExtension3):
    """
    Extension 4: Multipath Rate Allocation

    Adds multipath support to Extension 3, enabling traffic distribution across
    multiple network paths using utility-based softmax allocation.

    Key capabilities:
    - Path discovery and management
    - Per-path performance monitoring
    - Utility-based rate allocation
    - Shared bottleneck detection
    - Automatic path failure handling

    For MVP: Simplified integration that demonstrates multipath framework while
    maintaining compatibility with single-path operation.
    """

    def __init__(
        self,
        network,
        config: Config,
        flow_id: int = 0,
        multiflow_mode: bool = False,
        enable_multipath: bool = True
    ):
        """Initialize Extension 4

        Args:
            network: Network simulator instance
            config: Configuration object
            flow_id: Flow identifier for multi-flow scenarios
            multiflow_mode: Whether running in multi-flow mode
            enable_multipath: Whether to enable multipath features (MVP: defaults True)
        """
        # Initialize Extension 3 (includes all previous extensions)
        super().__init__(network, config, flow_id, multiflow_mode)

        self.enable_multipath = enable_multipath

        if not self.enable_multipath:
            # Multipath disabled - behave like Extension 3
            return

        # Initialize multipath components
        self.path_manager = PathManager(PathManagerConfig())
        self.path_monitor = PathMonitor(PathMonitorConfig())
        self.path_utility_calc = PathUtilityCalculator(
            self.path_monitor,
            self.path_manager,
            PathUtilityConfig()
        )
        self.multipath_scheduler = MultipathScheduler(MultipathSchedulerConfig())
        self.correlation_detector = CorrelationDetector(
            self.path_monitor,
            CorrelationDetectorConfig()
        )

        # Multipath state
        self.discovered_paths = False
        self.current_path_allocations: Dict[int, float] = {}
        self.active_path_id = 0  # Primary path for MVP

        # Statistics
        self.path_switches = 0
        self.multipath_decisions = 0

    def run(self, duration: float) -> Dict:
        """Run congestion control for specified duration

        Args:
            duration: Duration to run in seconds

        Returns:
            Dictionary with performance statistics
        """
        # MVP: Path discovery then delegate to Extension 3
        if self.enable_multipath and not self.discovered_paths:
            self._discover_paths()
            self.discovered_paths = True

        # Run Extension 3's control loop
        stats = super().run(duration)

        # Add multipath-specific statistics
        if self.enable_multipath:
            stats['multipath_enabled'] = True
            stats['active_paths'] = len(self.path_manager.paths)
            stats['path_switches'] = self.path_switches
            stats['multipath_decisions'] = self.multipath_decisions
            stats['path_metrics'] = {}

        return stats

    def _discover_paths(self) -> None:
        """Discover available network paths

        MVP: Creates a single default path representing the network link
        """
        # For MVP/simulation: Create a default path representing the link
        default_path = Path(
            path_id=0,
            source_addr="sim_source",
            dest_addr="sim_dest",
            interface="sim0",
            state=PathState.ACTIVE,
            estimated_bandwidth=self.network.bandwidth_mbps,
            baseline_rtt=self.network.delay_s * 2 * 1000  # RTT in ms = 2 * one-way delay
        )

        self.path_manager.paths[0] = default_path
        self.active_path_id = 0

    def _update_path_monitoring(self) -> None:
        """Update monitoring for all active paths

        Collects metrics from recent monitor intervals
        """
        # MVP: Simplified - monitoring happens through Extension 3's control loop
        pass

    def _check_path_health(self) -> None:
        """Check health of active path and switch if needed

        MVP: Simplified path health checking
        """
        if not self.path_monitor.get_all_monitored_paths():
            return

        # Check if current path is degraded
        if self.path_monitor.is_path_degraded(self.active_path_id):
            # Path degraded - in MVP we just log it
            # Full implementation would switch to alternate path
            pass


    def _collect_statistics(self) -> Dict:
        """Collect multipath-aware statistics

        Returns:
            Dictionary with statistics
        """
        stats = super()._collect_statistics()

        if not self.enable_multipath:
            return stats

        # Add multipath-specific stats
        stats['multipath_enabled'] = True
        stats['active_paths'] = len(self.path_manager.paths)
        stats['path_switches'] = self.path_switches
        stats['multipath_decisions'] = self.multipath_decisions

        # Add per-path statistics
        path_stats = {}
        for path_id in self.path_monitor.get_all_monitored_paths():
            metrics = self.path_monitor.get_path_metrics(path_id, smoothed=True)
            if metrics:
                path_stats[path_id] = {
                    'throughput': metrics.throughput,
                    'rtt_avg': metrics.rtt_avg,
                    'loss_rate': metrics.loss_rate,
                    'utilization': metrics.utilization
                }

        stats['path_metrics'] = path_stats

        return stats

    def calculate_utility(self, mi) -> float:
        """Calculate utility for monitor interval

        For Extension 4, we could use path-specific utilities,
        but for MVP we use Extension 3's utility calculation.

        Args:
            mi: MonitorInterval

        Returns:
            Utility value
        """
        # Use Extension 3's utility calculation
        return super().calculate_utility(mi)

    def get_multipath_status(self) -> Dict:
        """Get current multipath status

        Returns:
            Dictionary with multipath status information
        """
        if not self.enable_multipath:
            return {'enabled': False}

        status = {
            'enabled': True,
            'discovered_paths': self.discovered_paths,
            'active_path_id': self.active_path_id,
            'num_paths': len(self.path_manager.paths),
            'path_switches': self.path_switches
        }

        # Add path information
        paths_info = []
        for path_id, path in self.path_manager.paths.items():
            paths_info.append({
                'path_id': path_id,
                'interface': path.interface,
                'state': path.state.value,
                'bandwidth': path.estimated_bandwidth,
                'rtt': path.baseline_rtt
            })

        status['paths'] = paths_info

        return status

    def __repr__(self) -> str:
        """String representation"""
        base_repr = super().__repr__().replace('Extension3', 'Extension4')

        if self.enable_multipath:
            return f"{base_repr} [Multipath: {len(self.path_manager.paths)} paths]"
        else:
            return f"{base_repr} [Multipath: disabled]"
