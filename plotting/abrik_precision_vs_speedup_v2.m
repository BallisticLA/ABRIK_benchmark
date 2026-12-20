%{
Paper-ready convergence plot: 2x1 layout (single column, two rows).

  Row 1: digits of accuracy vs measured solver matvecs (nominal budget for legacy data)
  Row 2: digits of accuracy vs wall-clock time (seconds)

Six curves per subplot:
  - ABRIK b=4, 8, 16, 32  (4 curves)
  - Spectra               (1 curve)
  - RSVD (largest b_sz)   (1 curve)

The reader traces horizontally at a target accuracy to compare which method
reaches it sooner. Compare work only for solver-v1 files.

Usage:
  abrik_precision_vs_speedup_v2('path/to/file.csv')
  abrik_precision_vs_speedup_v2(T, meta)               % pre-parsed table
  abrik_precision_vs_speedup_v2(T, meta, 'Parent', tab) % embed in uitab
%}
function abrik_precision_vs_speedup_v2(arg1, arg2, nvargs)
    arguments
        arg1
        arg2 = []
        nvargs.Parent = []
    end
    if ~isempty(arg2) && istable(arg1)
        T = arg1;  meta = arg2;
    else
        [T, meta] = parse_abrik_csv(arg1);
    end

    % Only solver-v1 includes initialization and singular-vector recovery.
    measured = isfield(meta, 'measured') && meta.measured;
    if measured
        T = T(T.status ~= "failed" & T.k_res > 0 & isfinite(T.err) & T.err > 0, :);
        work = aggregate_abrik_runs(T, 'GroupByCount', true);
        work.x = work.actual_matvecs;
        axis_label = 'Matrix-vector products';
    else
        work = aggregate_abrik_runs(T);
        work.x = work.total_matvecs;
        axis_label = 'Nominal matvec budget';
    end
    T = aggregate_abrik_runs(T, 'TimeReduction', 'min');

    parent = nvargs.Parent;
    if isempty(parent), parent = gcf; end

    % 2x1 layout: row 1 = matvecs, row 2 = time
    tl = tiledlayout(parent, 2, 1, 'TileSpacing', 'compact', 'Padding', 'compact');

    % Colorblind-safe Wong (2011) palette — all 6 below distinguish under
    % deuteranopia/protanopia/tritanopia.
    % Color/marker slots 1..5 map to sorted abrik_bsizes, so when the sweep
    % includes b_sz=1 (Bergamo campaign onward) the assignment is
    %   b=1 → blue/circle, b=4 → orange/square, b=8 → bluish green/triangle,
    %   b=16 → vermillion/diamond, b=32 → sky blue/down-triangle.
    % When the sweep is the legacy b_sz ∈ {4, 8, 16, 32}, slot 5 (sky blue,
    % down-triangle) is simply unused.
    colors = [0.00 0.45 0.70;     % blue           — slot 1 (smallest ABRIK b)
              0.90 0.60 0.00;     % orange         — slot 2
              0.00 0.62 0.45;     % bluish green   — slot 3
              0.80 0.40 0.00;     % vermillion     — slot 4
              0.35 0.70 0.90;     % sky blue       — slot 5
              0.80 0.475 0.655];  % reddish purple — RSVD
    markers       = {'-o', '-s', '-^', '-d', '-v'};
    spectra_color = [0.00 0.00 0.00];      % black
    rsvd_color    = [0.80 0.475 0.655];    % Wong reddish purple

    abrik_bsizes = unique(T.b_sz(T.method == "ABRIK"));
    rsvd_bsizes  = unique(T.b_sz(T.method == "RSVD"));
    largest_rsvd_b = max(rsvd_bsizes);

    % ---- Row 1: digits vs total matvecs ----
    ax1 = nexttile(tl);
    hold(ax1, 'on'); grid(ax1, 'on');
    [h_handles, leg_labels] = plot_all_curves(ax1, work, abrik_bsizes, largest_rsvd_b, ...
                    colors, markers, spectra_color, rsvd_color, 'matvecs');
    ylabel(ax1, 'Digits of accuracy');
    xlabel(ax1, axis_label);
    set(ax1, 'XScale', 'log');
    mv_ticks = unique(double(work.x(work.x > 0)));
    if measured
        % Each series has its own abscissae. Use a common logarithmic grid.
        mv_ticks = 2.^(ceil(log2(min(mv_ticks))):floor(log2(max(mv_ticks))));
    end
    % Paper polish (2026-08-03): on a log axis, adjacent checkpoint labels
    % collide when their ratio is small (e.g. 16384 next to 20000). Keep every
    % tick mark but blank the EARLIER label of any pair closer than 1.25x.
    mv_labels = string(mv_ticks);
    for ti = 1:numel(mv_ticks)-1
        if mv_ticks(ti+1) / mv_ticks(ti) < 1.25, mv_labels(ti) = ""; end
    end
    set(ax1, 'XTick', mv_ticks, 'XTickLabel', mv_labels);

    % ---- Row 2: digits vs wall-clock time ----
    ax2 = nexttile(tl);
    hold(ax2, 'on'); grid(ax2, 'on');
    plot_all_curves(ax2, T, abrik_bsizes, largest_rsvd_b, ...
                    colors, markers, spectra_color, rsvd_color, 'time');
    ylabel(ax2, 'Digits of accuracy');
    xlabel(ax2, 'Time (s)');
    set(ax2, 'XScale', 'log');

    % Shared legend on the TOP subplot, north-west (2026-08-04, Max: it must not
    % cover the data; digits-of-accuracy curves rise to the right, so the upper
    % left is the empty corner in both panels).
    legend(ax1, h_handles, leg_labels, 'Location', 'northwest');

    % Uniform y-axis (digits) across both subplots. Exclude the exact GESDD
    % reference (err ~ eps, not drawn as a curve) from the range, so the axis fits
    % the plotted methods; otherwise a full-SVD reference stretches the axis toward
    % ~16 digits and flattens adversarial cases where the methods reach only a
    % couple of digits.
    all_err = [T.err(T.method ~= "GESDD"); work.err(work.method ~= "GESDD")];
    all_err = all_err(all_err > 0 & isfinite(all_err));
    if ~isempty(all_err)
        yl = [min(log10(1 ./ all_err)) - 0.5, ...
              max(log10(1 ./ all_err)) + 0.5];
        ylim(ax1, yl); ylim(ax2, yl);
    end

    % Figure title
    title_parts = {};
    if meta.input_matrix ~= ""
        [~, fname, ~] = fileparts(meta.input_matrix);
        title_parts{end+1} = fname;
    end
    if meta.input_size ~= ""
        title_parts{end+1} = meta.input_size;
    end
    title_parts{end+1} = ternary(meta.is_sparse, 'sparse', 'dense');
    if meta.budget > 0
        title_parts{end+1} = sprintf('nominal budget=%d', meta.budget);
    end
    title(tl, strjoin(title_parts, '  |  '), 'FontSize', 19, 'Interpreter', 'none');
end

%% -----------------------------------------------------------------------
function [handles, labels] = plot_all_curves(ax, T, abrik_bsizes, largest_rsvd_b, ...
                                              colors, markers, spectra_color, rsvd_color, mode)
% Plots all 6 curves on ax. mode = 'matvecs' or 'time'.
% Returns handle array and label cell for the legend.
    handles = gobjects(numel(abrik_bsizes) + 2, 1);
    labels  = cell(numel(abrik_bsizes) + 2, 1);

    for i = 1:numel(abrik_bsizes)
        b = abrik_bsizes(i);
        rows = T(T.method == "ABRIK" & T.b_sz == b, :);
        rows = sortrows(rows, 'total_matvecs');
        [x, y] = curve_xy(rows, mode);
        ci = min(i, size(colors, 1));
        mk = markers{min(i, numel(markers))};
        handles(i) = plot(ax, x, y, mk, 'Color', colors(ci,:), ...
                          'MarkerSize', 8);
        labels{i} = sprintf('ABRIK b=%d', b);
    end

    % Spectra
    rows = T(T.method == "Spectra", :);
    rows = sortrows(rows, 'total_matvecs');
    [x, y] = curve_xy(rows, mode);
    n_abrik = numel(abrik_bsizes);
    handles(n_abrik + 1) = plot(ax, x, y, '-p', 'Color', spectra_color, ...
                                'MarkerFaceColor', spectra_color, 'MarkerSize', 8);
    labels{n_abrik + 1} = 'Spectra';

    % RSVD (largest block size)
    rows = T(T.method == "RSVD" & T.b_sz == largest_rsvd_b, :);
    rows = sortrows(rows, 'total_matvecs');
    [x, y] = curve_xy(rows, mode);
    handles(n_abrik + 2) = plot(ax, x, y, '--v', 'Color', rsvd_color, ...
                                'MarkerFaceColor', rsvd_color, 'MarkerSize', 8);
    labels{n_abrik + 2} = sprintf('RSVD b=%d', largest_rsvd_b);
end

%% -----------------------------------------------------------------------
function [x, y] = curve_xy(rows, mode)
    mask = rows.err > 0 & isfinite(rows.err);
    rows = rows(mask, :);
    y = log10(1 ./ rows.err);
    if strcmp(mode, 'matvecs')
        x = double(rows.x);
    else
        x = double(rows.elapsed_us) / 1e6;
        y = y(x > 0);
        x = x(x > 0);
    end
end

%% -----------------------------------------------------------------------
function v = ternary(cond, a, b)
    if cond, v = a; else, v = b; end
end
