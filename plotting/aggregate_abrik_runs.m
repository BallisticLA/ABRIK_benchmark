%{
Reduces a multi-run ABRIK speed-comparison table to one row per
(method, b_sz, total_matvecs) cell.

Inputs:
  T : table from parse_abrik_csv with columns
      run, method, b_sz, total_matvecs, err, elapsed_us
  opts (optional name/value pairs):
      'TimeReduction' : 'median' (default) | 'min' | 'mean'
      'ErrReduction'  : 'median' (default) | 'min' | 'mean'
                        (err is mostly deterministic up to RNG so the choice
                         rarely matters; median is robust to occasional spikes)

Output:
  T_agg : table with the same column names as T plus 'n_runs' (count per cell).
          'run' column is replaced with NaN (no longer meaningful after reduction);
          it is retained so downstream code that expects the 6-column layout
          still parses.

Usage:
  T = parse_abrik_csv(file);
  T_agg = aggregate_abrik_runs(T);

For single-run (legacy) CSVs, T_agg is structurally identical to T except for
the n_runs=1 column.
%}
function T_agg = aggregate_abrik_runs(T, varargin)
    p = inputParser;
    addParameter(p, 'TimeReduction', 'median');
    addParameter(p, 'ErrReduction',  'median');
    addParameter(p, 'GroupByCount', false);
    parse(p, varargin{:});
    time_fn = pick_reducer(p.Results.TimeReduction);
    err_fn  = pick_reducer(p.Results.ErrReduction);

    if p.Results.GroupByCount
        % Split a checkpoint when the seeds actually used different amounts of work.
        [G, methods, b_sz, total_matvecs, actual_agg] = findgroups( ...
            T.method, T.b_sz, T.total_matvecs, T.actual_matvecs);
    else
        [G, methods, b_sz, total_matvecs] = findgroups(T.method, T.b_sz, T.total_matvecs);
        % A varying count has no single value for the time panel.
        actual_agg = splitapply(@common_count, T.actual_matvecs, G);
    end
    err_agg     = splitapply(@(x) err_fn(double(x)),       T.err,        G);
    elapsed_agg = splitapply(@(x) round(time_fn(double(x))), T.elapsed_us, G);
    n_runs      = splitapply(@numel, T.err, G);
    % 2026-09 columns, carried so a plotter can mask or mark points whose residual covers
    % fewer than target_rank triplets: the smallest coverage in the group, and the status
    % of its first row (-1 and "" for files that predate the columns).
    kres_agg    = splitapply(@(x) min(x), T.k_res, G);
    status_agg  = splitapply(@(s) s(1), T.status, G);

    T_agg = table( ...
        nan(size(methods), 'double'), ...     % run placeholder
        methods, ...
        int64(b_sz), ...
        int64(total_matvecs), ...
        int64(actual_agg), ...
        err_agg, ...
        int64(elapsed_agg), ...
        int64(n_runs), ...
        int64(kres_agg), ...
        status_agg, ...
        'VariableNames', {'run', 'method', 'b_sz', 'total_matvecs', 'actual_matvecs', ...
                          'err', 'elapsed_us', 'n_runs', 'k_res', 'status'});
end

function x = common_count(v)
    x = v(1);
    if any(v ~= x), x = int64(-1); end
end

function f = pick_reducer(name)
    switch lower(name)
        case 'median', f = @median;
        case 'min',    f = @min;
        case 'mean',   f = @mean;
        otherwise
            error('aggregate_abrik_runs:badReduction', 'Unknown reducer: %s', name);
    end
end
