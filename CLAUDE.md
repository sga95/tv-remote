# For an assistant that works here

This repository is public: what you push, or write in a pull request, can be read by everybody at once and stays in the history.

- First thing, once per copy: `python3 home_data.py --hook`. From then on `git push` stops when a file, a picture or a commit message could say something about a home.
- Before you open or edit a pull request, an issue, a comment or a release: write the text in a file and run `python3 home_data.py --text FILE`.
- Never an hour of what happened in the maintainer's home, never the name of a computer there: count the nights, leave the hours out. Not in `home_data_ok.txt` either.
- A new line in `home_data_ok.txt` is not yours to decide: put it word for word in front of the owner when you ask for the merge (`python3 home_data.py --new origin/main`).
- A new or changed picture: open it and look at it before you accept its line.
- The rest is in [CONTRIBUTING.md](CONTRIBUTING.md).
