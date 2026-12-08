# A tour of jdo on a made-up sprint board: grouping by epic and by assignee,
# showing only your cards, and moving one of them through the workflow.
# Re-record with `mise run demo` (or demo/record.sh).

Output demo/output/demo.gif
Source demo/setup.tape

Sleep 1s
Type "jdo"
Sleep 800ms
Enter
Sleep 3.5s
Screenshot demo/output/demo.png

# Group by epic: each epic is a section with a board of its own.
Type "g"
Sleep 3s
# Fold every section to see the epics at a glance, then open them again.
Type "Z"
Sleep 2.5s
Type "Z"
Sleep 1.5s

# Group by assignee.
Type "g"
Sleep 3s
# Back to the plain board.
Type "g"
Sleep 1.5s

# Only my cards.
Type "a"
Sleep 2.5s

# Move mode: the columns the card's workflow can reach light up.
Type "m"
Sleep 1.5s
Type "l"
Sleep 700ms
Type "l"
Sleep 700ms
Type "l"
Sleep 1.2s
Enter
Sleep 2.5s

# Everyone's cards again, with mine now in progress.
Type "a"
Sleep 3.5s
