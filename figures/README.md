# Figures Directory

This directory contains all images used in the research paper (`paper.tex`).

## Organization

### Extension 1: Application-Aware Utilities
- `EXT1_01_utility_score_comparison.png` - Utility score comparison by application type
- `EXT1_02_application_specific_metrics.png` - Application-specific performance metrics

### Extension 2: Wireless Loss Differentiation
- `EXT2_01_loss_rate_comparison.png` - Loss rate comparison
- `EXT2_02_throughput_over_time.png` - Throughput over time in wireless scenarios
- `EXT2_03_utility_score_wireless.png` - Utility scores in wireless environments
- `ext2_workflow.png` - Complete wireless loss differentiation workflow diagram

### Extension 3: Distributed Fairness Control
- `EXT3_01_jfi_over_time.png` - Jain's Fairness Index over time
- `EXT3_02_convergence_time.png` - Convergence time comparison
- `EXT3_03_per_flow_throughput.png` - Per-flow throughput distribution
- `ext3_components.png` - Fairness control components architecture diagram

### Extension 4: Multipath Rate Allocation
- `EXT4_01_aggregate_throughput.png` - Aggregate throughput comparison
- `EXT4_02_aggregate_loss_rate.png` - Aggregate loss rate
- `EXT4_03_per_path_throughput.png` - Per-path throughput distribution analysis
- `ext4_arch.png` - Multipath execution cycle architecture diagram

## Additional Images

The directory also contains source images extracted from the PowerPoint presentation (`image*.png`, `image*.jpg`). These are kept for reference but the primary images used in the paper are those listed above.

## Usage in LaTeX

All images are referenced in `paper.tex` using relative paths:
```latex
\includegraphics[width=0.9\columnwidth]{figures/FILENAME.png}
```

For full-width figures spanning both columns:
```latex
\begin{figure*}[t]
\includegraphics[width=\textwidth]{figures/FILENAME.png}
\end{figure*}
```
