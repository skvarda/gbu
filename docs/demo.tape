# From the repo root with this checkout's gbu on PATH: vhs docs/demo.tape
# Scripted offline run. Aim for a GIF under 3 MB. If larger, drag it into
# GitHub's Markdown editor and embed the hosted URL to keep the repo lean.
Output docs/demo.gif
Require bash
Require fold
Require gbu

Set Shell bash
Set Theme "GruvboxDark"
Set Width 1280
Set Height 1000
Set Padding 30
Set FontSize 18
Set LineHeight 1.15
Set Framerate 7
Set CursorBlink false
Set TypingSpeed 65ms

# Wrap long lines at spaces and pace the recording. The file stays unchanged.
Hide
Type@1ms `unset PROMPT_COMMAND; PS1='\[\e[1;33m\]$ \[\e[0m\]'`
Enter
Type@1ms `tmp=$(mktemp -d) && cd "$tmp" || exit`
Enter
Type@1ms `pace() { fold -s -w 96 | while IFS= read -r line; do printf '%s\n' "$line"; case "$line" in U1:*|B2*|*"retrying once"*|Votes:*|"## The Standoff"|"### Round 1 (blind)"|"### Round 2") sleep 2 ;; *) sleep 0.25 ;; esac; done; }`
Enter
Type@1ms `gbu() { command gbu "$@" | pace; }`
Enter
Type@1ms `cat() { command cat "$@" | sed -n '/^## The Verdict$/,$p' | sed '/^<!-- Run trace/,$d; /^---$/d' | pace; }`
Enter
Sleep 300ms
Ctrl+L
Sleep 300ms
Type@1ms `gbu --dry-run --out demo.md`
Enter
Wait+Screen@30s /Wrote demo[.]md/
Sleep 500ms
Ctrl+L
Sleep 300ms
Show

Type "cat demo.md"
Enter
Wait+Screen@30s /Five hundred repos/
Sleep 4s

Ctrl+L
Sleep 400ms
Type "gbu --dry-run --out demo.md"
Enter
Wait+Screen@30s /Wrote demo[.]md/
Sleep 2s

Hide
Type@1ms `rm demo.md && cd .. && rmdir "$tmp"`
Enter
Sleep 300ms
