#!/bin/sh
# Re-record the demo GIF and screenshot in demo/output with VHS
# (https://github.com/charmbracelet/vhs; it needs ttyd and ffmpeg).
#
# The tape runs jdo against demo/fake_jira.py's pretend Jira site, so recording
# needs no Jira account and shows only made-up people and tickets.
set -eu

cd "$(dirname "$0")/.."
cargo build --release --quiet
for tape in demo/demo.tape; do
    vhs "$tape"
done
echo "recorded into demo/output"
