# files the studies written so far on main: ship.sh "message"
set -e
cd /home/user/st; git add -A; git commit -qm "$1" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01PhSLT6fVtTBvmsx28h9ZaQ" || true; git push -q
cd /home/user/stock-bot; git pull -q --rebase; cp /home/user/st/scan/studies/*.json scan/studies/; git add scan/studies; git commit -qm "$1" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01PhSLT6fVtTBvmsx28h9ZaQ"; git push -q origin HEAD:main; git log --oneline | head -1
