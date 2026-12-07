#!/bin/bash

# Function to log messages to both terminal and syslog
log() {
    local message="$1"
    echo "$message"
    logger -t "system-health" "$message"
}

# Function to get average CPU usage over all cores
get_cpu_usage() {
    # Read first line of /proc/stat
    cpu=($(head -n1 /proc/stat))
    idle=${cpu[4]}
    total=0
    for value in "${cpu[@]:1}"; do
        total=$((total + value))
    done

    # Wait 1 second to measure usage
    sleep 1

    # Read again
    cpu2=($(head -n1 /proc/stat))
    idle2=${cpu2[4]}
    total2=0
    for value in "${cpu2[@]:1}"; do
        total2=$((total2 + value))
    done

    # Calculate CPU usage
    diff_idle=$((idle2 - idle))
    diff_total=$((total2 - total))
    cpu_usage=$(awk "BEGIN {printf \"%.2f\", (1 - $diff_idle / $diff_total) * 100}")
    echo "$cpu_usage"
}

# Function to get RAM usage percentage
get_ram_usage() {
    free -m | awk 'NR==2{printf "%.2f", $3*100/$2 }'
}

# Infinite loop to log every 10 seconds
while true; do
    TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')
    CPU=$(get_cpu_usage)
    RAM=$(get_ram_usage)

    log "$TIMESTAMP - CPU: $CPU% RAM: $RAM%"
    sleep 10
done
