# Installation

Tried from nothing on Ubuntu 24.04 with Python 3.13 and PostgreSQL 16, by a new user following steps 2 to 4: it took 35 seconds. The tests run on Python 3.12. **Not tried on Windows or macOS.** The parts exist for both, so it should work; please write down what does not.

## 1. What has to be there

| Program | Version | For |
|---|---|---|
| Python | 3.12 or 3.13 | the program |
| PostgreSQL | 16 | the database |
| Git | any | fetching the program |
| LibreOffice | 7 or later, optional | old `.doc` files, reports as PDF |

Ubuntu 24.04:

```sh
sudo apt-get install python3-venv postgresql git libreoffice-writer
sudo -u postgres createuser --createdb "$USER"
```

macOS and Windows: take the installers from python.org, postgresql.org, git-scm.com and libreoffice.org. The PostgreSQL installer for Windows asks for a password for the user `postgres`; keep it, step 3 needs it.

## 2. The program

```sh
git clone https://github.com/wigojese/georgian-text-research-digital-humanities-engine.git gtrdh
cd gtrdh
python3 -m venv .venv                      # Windows: py -3.12 -m venv .venv
. .venv/bin/activate                       # Windows: .venv\Scripts\activate
pip install -e .
gtrdh --version
```

`-e` keeps the program in this folder, so do not delete it. To change the program, install with `pip install -e ".[dev]"` and see the [developer guide](../developer-guide/README.md).

## 3. The database

```sh
createdb gtrdh
gtrdh db migrate
```

If the database has another name, another user or a password, name it before every use:

```sh
export GTRDH_DSN="host=localhost dbname=gtrdh user=postgres"     # Windows PowerShell: $env:GTRDH_DSN = "..."
```

Do not write the password there. PostgreSQL reads it from `~/.pgpass`, on Windows from `%APPDATA%\postgresql\pgpass.conf`, one line: `localhost:5432:gtrdh:postgres:PASSWORD`.

Your files are kept in `~/.local/share/gtrdh/store`. Another place: `export GTRDH_STORE=/path`. `export GTRDH_BY="Your name"` saves you from writing `--by` each time.

## 4. Does it work?

```sh
gtrdh import data/sample/sample.txt --record data/sample/sample.yaml --by "Your name"
gtrdh tokenize 1 --period modern --by "Your name"
gtrdh analyse words --documents 1 --by "Your name"
gtrdh verify                               # compares every file and text with its fingerprint
gtrdh app --by "Your name"                 # prints an address; open it in the browser
```

Stop the interface with Ctrl+C.

## 5. The skill for Claude

The folder `.claude/skills/georgian-text-research` is found by Claude Code by itself when it is started inside this folder. For the Claude app, make a zip of that folder and add it in the settings under skills.

## Updating

```sh
git pull && pip install -e . && gtrdh db migrate
```

Make a backup first: [interface and reports](interface-and-reports.md#backup). Migrations only go forward.

## When something fails

| Message | Reason |
|---|---|
| `database "gtrdh" does not exist` | step 3, `createdb` |
| `connection refused` | PostgreSQL is not running: `sudo service postgresql start` |
| `password authentication failed` | the line in `pgpass` does not fit host, database or user |
| `relation ... does not exist` | `gtrdh db migrate` |
| no PDF, but Word works | LibreOffice is missing |
