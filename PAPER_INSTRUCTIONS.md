# Research Paper Compilation Instructions

## Overview

A comprehensive research paper has been generated in `paper.tex` documenting the PCC Vivace Extensions project with 4 advanced congestion control extensions.

## Paper Structure

The paper is organized as follows:

1. **Abstract** - Concise summary of all contributions
2. **Introduction** - Motivation, problem statement, and contributions
3. **Background and Related Work** - TCP, PCC Vivace, BBR, and specialized protocols
4. **System Architecture** - Overall design and extension hierarchy
5. **Extension 1: Application-Aware Utilities** - Traffic classification and specialized utility functions
6. **Extension 2: Wireless Loss Differentiation** - Loss classification and adaptive coefficients
7. **Extension 3: Distributed Fairness Control** - Contention detection and cooperative exploration
8. **Extension 4: Multipath Rate Allocation** - Softmax-based path allocation
9. **Implementation** - Architecture, design decisions, and testing
10. **Evaluation** - Comprehensive performance analysis
11. **Discussion** - Tradeoffs, limitations, and future work
12. **Conclusion** - Summary of contributions
13. **References** - 19 key references

**Total Length:** Approximately 14 pages in two-column format

## Image Placeholders

The paper includes placeholders for the following figures. Replace them with actual images during compilation:

### Figure 1: System Architecture
- **Location:** Section 3 (System Architecture)
- **Placeholder text:** `[PLACEHOLDER: System Architecture Diagram]`
- **Suggested content:** Block diagram showing Baseline → Ext1 → Ext2 → Ext3 → Ext4 hierarchy
- **Source:** Design diagram or flowchart

### Figure 2: Extension 1 Architecture
- **Location:** Section 4 (Extension 1)
- **Placeholder text:** `[PLACEHOLDER: Extension 1 Architecture]`
- **Suggested content:** Pipeline showing Packets → Classifier → Meta-Controller → Utility Bank
- **Source:** `plots/EXT1_01_utility_score_comparison.png` or custom diagram

### Figure 3: Loss Classification Workflow
- **Location:** Section 5 (Extension 2)
- **Placeholder text:** `[PLACEHOLDER: Loss Classification Workflow]`
- **Suggested content:** Loss Events + RTT Samples → Correlation → λ Adjustment
- **Source:** Flowchart or `plots/EXT2_02_throughput_over_time.png`

### Figure 4: Fairness Control Components
- **Location:** Section 6 (Extension 3)
- **Placeholder text:** `[PLACEHOLDER: Fairness Control Components]`
- **Suggested content:** 4 parallel components (Contention Detector, Queue Estimator, Explorer, Controller)
- **Source:** Component diagram or `plots/EXT3_01_jfi_over_time.png`

### Figure 5: Multipath Architecture
- **Location:** Section 7 (Extension 4)
- **Placeholder text:** `[PLACEHOLDER: Multipath Architecture]`
- **Suggested content:** Multiple paths with utility-based allocation
- **Source:** `plots/EXT4_03_per_path_throughput.png`

### Figure 6: Extension 1 Results
- **Location:** Section 9.2 (Evaluation - Extension 1)
- **Placeholder text:** `[PLACEHOLDER: Extension 1 Results]`
- **Suggested content:** Utility comparison bar chart, Application-specific metrics
- **Source:** `plots/EXT1_01_utility_score_comparison.png` and `plots/EXT1_02_application_specific_metrics.png`

### Figure 7: Extension 2 Results
- **Location:** Section 9.3 (Evaluation - Extension 2)
- **Placeholder text:** `[PLACEHOLDER: Extension 2 Results]`
- **Suggested content:** Throughput vs. loss rate curves, Loss classification accuracy
- **Source:** `plots/EXT2_01_loss_rate_comparison.png`, `plots/EXT2_02_throughput_over_time.png`, `plots/EXT2_03_utility_score_wireless.png`

### Figure 8: Extension 3 Results
- **Location:** Section 9.4 (Evaluation - Extension 3)
- **Placeholder text:** `[PLACEHOLDER: Extension 3 Results]`
- **Suggested content:** JFI over time, Per-flow throughput convergence
- **Source:** `plots/EXT3_01_jfi_over_time.png`, `plots/EXT3_02_convergence_time.png`, `plots/EXT3_03_per_flow_throughput.png`

### Figure 9: Extension 4 Results
- **Location:** Section 9.5 (Evaluation - Extension 4)
- **Placeholder text:** `[PLACEHOLDER: Extension 4 Results]`
- **Suggested content:** Aggregate throughput comparison, Per-path rate allocation
- **Source:** `plots/EXT4_01_aggregate_throughput.png`, `plots/EXT4_02_aggregate_loss_rate.png`, `plots/EXT4_03_per_path_throughput.png`

## How to Add Images

1. **Replace placeholder with includegraphics:**

   Find this in the LaTeX:
   ```latex
   \fbox{\parbox{0.9\columnwidth}{\centering [PLACEHOLDER: Figure Name]}}
   ```

   Replace with:
   ```latex
   \includegraphics[width=0.9\columnwidth]{path/to/your/image.png}
   ```

2. **Example for Figure 6 (Extension 1 Results):**

   Original:
   ```latex
   \begin{figure}[t]
   \centering
   \fbox{\parbox{0.9\columnwidth}{\centering [PLACEHOLDER: Extension 1 Results]\\
   Utility comparison bar chart\\
   Application-specific metrics}}
   \caption{Extension 1: Utility improvements by traffic type}
   \label{fig:ext1_results}
   \end{figure}
   ```

   Replace with:
   ```latex
   \begin{figure}[t]
   \centering
   \includegraphics[width=0.9\columnwidth]{plots/EXT1_01_utility_score_comparison.png}
   \caption{Extension 1: Utility improvements by traffic type}
   \label{fig:ext1_results}
   \end{figure}
   ```

3. **For multi-panel figures:**

   Use subfigure or combine multiple images:
   ```latex
   \begin{figure*}[t]
   \centering
   \begin{subfigure}[b]{0.48\textwidth}
       \includegraphics[width=\textwidth]{plots/EXT2_01_loss_rate_comparison.png}
       \caption{Loss rate comparison}
   \end{subfigure}
   \hfill
   \begin{subfigure}[b]{0.48\textwidth}
       \includegraphics[width=\textwidth]{plots/EXT2_02_throughput_over_time.png}
       \caption{Throughput over time}
   \end{subfigure}
   \caption{Extension 2: Wireless loss differentiation performance}
   \label{fig:ext2_results}
   \end{figure*}
   ```

## Compilation Instructions

### Basic Compilation (pdflatex)

```bash
cd /home/user/PCCVivaceExtensions
pdflatex paper.tex
bibtex paper
pdflatex paper.tex
pdflatex paper.tex
```

### Using latexmk (recommended)

```bash
latexmk -pdf paper.tex
```

### Clean Build

```bash
latexmk -c  # Clean auxiliary files
latexmk -C  # Clean including PDF
```

## Required LaTeX Packages

All standard packages are included in the preamble:
- `graphicx` - For image inclusion
- `amsmath`, `amssymb` - For mathematical notation
- `cite` - For citation management
- `url`, `hyperref` - For URLs and hyperlinks
- `booktabs` - For professional tables
- `multirow` - For table formatting
- `balance` - For balanced columns on last page

If using subfigures, add to preamble:
```latex
\usepackage{subcaption}
```

## Tables in the Paper

The paper includes two main tables with actual data:

1. **Table 1: Extension 1 Performance** (Section 9.2)
   - Shows throughput, latency, and utility gains for different traffic types
   - Data based on results in `results/extension1/`

2. **Table 2: Extension 3 Fairness Metrics** (Section 9.4)
   - Compares JFI, convergence time, and loss across protocols
   - Data based on results in `results/extensions_1_2_3/`

These tables contain synthesized results from the evaluation data.

## Customization Tips

### Adjusting Paper Length

- **To reduce length:** Remove some evaluation subsections, compress related work
- **To expand:** Add more implementation details, additional evaluation scenarios

### Formatting Options

- **Single column:** Change `\documentclass[10pt,twocolumn]{article}` to `\documentclass[10pt]{article}`
- **Different font size:** Change `10pt` to `11pt` or `12pt`
- **Page margins:** Adjust `\usepackage[margin=1in]{geometry}` to desired margins

### Citation Style

- Current style: `abbrv` (abbreviated names)
- Alternatives: `plain`, `alpha`, `ieeetr`
- Change in: `\bibliographystyle{abbrv}`

## Paper Statistics

- **Sections:** 12 main sections + references
- **Figures:** 9 placeholders for images
- **Tables:** 2 data tables
- **Equations:** 35+ numbered equations
- **References:** 19 citations
- **Estimated length:** 14 pages (two-column, 10pt font)
- **Estimated compile time:** 10-15 seconds

## Key Features of the Paper

1. **Academic Rigor:** Follows standard conference paper format (NSDI/SIGCOMM style)
2. **Clear Structure:** Logical flow from motivation → design → implementation → evaluation
3. **Formal Notation:** Mathematical formulations for all algorithms
4. **Comprehensive Evaluation:** Multiple dimensions with quantitative results
5. **Honest Discussion:** Acknowledges limitations and tradeoffs
6. **Professional Presentation:** Publication-ready formatting

## Additional Files to Generate (Optional)

### Cover Letter
Create `cover_letter.tex` for journal submission

### Supplementary Material
Create `supplementary.tex` for:
- Extended proofs
- Additional experimental results
- Implementation details

### Poster/Presentation
Use paper content to create conference poster or slides

## Troubleshooting

### Common Issues

1. **Missing packages:**
   ```bash
   sudo apt-get install texlive-full  # Ubuntu/Debian
   # or
   sudo yum install texlive-scheme-full  # RHEL/CentOS
   ```

2. **Bibliography not appearing:**
   - Ensure you run `bibtex paper` after first `pdflatex` run
   - Check for `.bib` file errors

3. **Figures not appearing:**
   - Verify image paths are correct
   - Ensure images are in supported formats (PNG, PDF, JPG)
   - Check file permissions

4. **Overfull hbox warnings:**
   - These are usually okay for draft versions
   - Adjust column width or text for final version

## Next Steps After Compilation

1. **Proofread** the entire paper carefully
2. **Verify** all figures display correctly
3. **Check** table alignment and data accuracy
4. **Validate** all cross-references work (sections, figures, tables)
5. **Review** citations for completeness
6. **Format** according to target venue requirements
7. **Generate** PDF/A for archival submission if needed

## Target Venues

This paper is suitable for submission to:

- **Conferences:** NSDI, SIGCOMM, IMC, CoNEXT, INFOCOM
- **Journals:** IEEE/ACM Transactions on Networking, Computer Networks
- **Workshops:** HotNets, APNet, NetAI

Adjust formatting and length according to specific venue requirements.

## Contact

For questions about the paper content or compilation issues, refer to:
- README.md (project overview)
- src/ directory (implementation details)
- results/ directory (evaluation data)
- tests/ directory (test cases and validation)

---

**Generated:** November 2025
**Status:** Ready for compilation and image insertion
**License:** Educational/Research Use
