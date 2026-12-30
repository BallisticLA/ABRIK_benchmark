#!/bin/bash
# Read-only check for host-level explanations of unusually variable runtimes.
# Run on the allocated Linux server during the measurements. No tracing.
set -eu
test "$(hostname)" = xeon-node
export LC_ALL=C TZ=UTC
date -u
uptime
for f in /proc/sys/kernel/numa_balancing /sys/kernel/mm/transparent_hugepage/enabled \
    /sys/devices/system/cpu/online /sys/devices/system/cpu/intel_pstate/status \
    /sys/devices/system/cpu/intel_pstate/{min_perf_pct,max_perf_pct,no_turbo} \
    /proc/sys/kernel/sched_autogroup_enabled /sys/fs/cgroup/cpu.max; do
    if test -r "$f"; then printf '%s ' "$f"; cat "$f"; fi
done
for item in scaling_governor scaling_driver energy_performance_preference cpuinfo_max_freq base_frequency; do
    echo "$item (policies by value)"
    cat /sys/devices/system/cpu/cpufreq/policy*/"$item" 2>/dev/null | sort | uniq -c
done
for item in core_throttle_count package_throttle_count; do
    echo "$item (logical CPUs by value)"
    cat /sys/devices/system/cpu/cpu*/thermal_throttle/"$item" 2>/dev/null | sort | uniq -c | head -12
done
grep -E '^(pswpin|pswpout|oom_kill) ' /proc/vmstat
command -v journalctl >/dev/null || exit 0
echo 'Kernel warnings about resources or CPU health since measurement start (if any)'
journalctl -b -k --no-pager --since '2026-12-28 21:52:43' -p warning -o short-iso \
    -g 'throttl|thermal|machine check|hardware error|oom-kill|out of memory|soft lockup|hard lockup|EDAC|mce:|segfault|hung task' | head -20
echo 'Campaign processes'
ps -eo pid,etime,pcpu,rss,nlwp,comm | grep -E 'ABRIK_|export_spectrum|PID' || :
