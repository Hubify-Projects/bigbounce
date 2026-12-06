# Independent method checks

Codex/Astra reviewed the registered lattice and emphasized reporting the best sampled point, quantifying endpoint admissibility, and distinguishing the primary/reconstruction covariance approximation. The final scan rejects trial moves where the conservative energy cap fails. This does not certify a constrained optimum if the search stalls on the cap.

Claude Code Sonnet 5.5 via first-party OAuth reviewed the public method. It identified non-smooth local optimization near the energy boundary and winner selection across the grid as the principal interpretation risks. It suggested diverse restarts and up-front null simulations for model selection. Neither reviewer had measured grid scores. The protocol limits the reported optimum to the registered discrete grid and includes the null control and an alternate start for the best eligible sampled point.

Provider messages do not establish the check of the reference energy fractions. Those values come from the independent numerical integration and the CAMBER calculations recorded in the archive.
