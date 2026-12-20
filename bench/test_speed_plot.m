function test_speed_plot
% Check the plotted coordinates, including a legacy file with partial counts.
    root = fileparts(fileparts(mfilename('fullpath')));
    addpath(fullfile(root, 'plotting'));
    file = [tempname '.csv'];
    cleanup = onCleanup(@() delete(file)); %#ok<NASGU>
    rows = ["run, method, b_sz, total_matvecs, actual_matvecs, err, elapsed_us, k_res, status"; ...
            "0, ABRIK, 4, 128, 132, 1e-6, 300, 10, budget"; ...
            "1, ABRIK, 4, 128, 130, 1e-3, 100, 10, rank_deficient"; ...
            "0, RSVD, 32, 128, 256, 1e-2, 600, 10, done"; ...
            "0, Spectra, 0, 128, 120, 1e-8, 450, 10, done"];
    writelines(["# Matvec accounting: solver-v1"; rows], file);
    check_axes(file, 'Matrix-vector products', [130 132], 120, 256);
    writelines(rows, file);
    check_axes(file, 'Nominal matvec budget', 128, 128, 128);
    disp('Speed plot checks passed.');
end

function check_axes(file, label, abrik, spectra, rsvd)
    fig = figure('Visible', 'off');
    cleanup = onCleanup(@() close(fig)); %#ok<NASGU>
    [T, meta] = parse_abrik_csv(file);
    abrik_precision_vs_speedup_v2(T, meta, 'Parent', fig);
    panels = findall(fig, 'Type', 'axes');
    top = panels(arrayfun(@(ax) strcmp(ax.XLabel.String, label), panels));
    bottom = panels(arrayfun(@(ax) strcmp(ax.XLabel.String, 'Time (s)'), panels));
    assert(isscalar(top) && isscalar(bottom));
    for i = 1:numel(top.Children)
        h = top.Children(i);
        switch h.Marker
            case 'o', expected = abrik;
            case 'pentagram', expected = spectra;
            case 'p', expected = spectra;
            case 'v', expected = rsvd;
            otherwise, error('Unexpected curve');
        end
        assert(isequal(sort(h.XData(:))', expected));
    end
    assert(numel(top.Children) == 3);
    line = findobj(bottom, 'Type', 'line', 'Marker', 'o');
    assert(isscalar(line) && abs(line.XData - 1e-4) < 1e-12);
end
