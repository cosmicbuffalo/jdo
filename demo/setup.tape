# Shared, hidden setup for the demo tapes: start demo/fake_jira.py's pretend
# Jira site, point a throwaway jdo config and fake credentials at it, and make
# `jdo` run the binary demo/record.sh just built.

Set Shell "bash"
Set FontSize 14
Set Width 1600
Set Height 900
Set Padding 16
Set TypingSpeed 60ms
Set Theme "Catppuccin Mocha"

Hide
Type `DEMO=$(mktemp -d) && mkdir -p $DEMO/jdo && cp demo/config.toml $DEMO/jdo/` Enter
Type `python3 -I demo/fake_jira.py --port-file $DEMO/port & until [ -s $DEMO/port ]; do sleep 0.1; done` Enter
Type `export XDG_CONFIG_HOME=$DEMO JIRA_BASE_URL=http://127.0.0.1:$(cat $DEMO/port) JIRA_EMAIL=demo@example.com JIRA_API_TOKEN=demo PS1='$ '` Enter
Type `jdo() { target/release/jdo "$@"; }` Enter
Type "clear" Enter
Show
