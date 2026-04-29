# QuestScript Compiler and VM

QuestScript is a small DSL for interactive text-adventure games. This project implements a full compiler pipeline (lexer, parser, semantic analysis, optimizer) and a tree-walking VM.

## Requirements

- Python 3.9+ recommended
- Flask (only for the web UI)

## Run (CLI)

```bash
python main.py game.adv
```

## Run (Web UI)

```bash
python -m pip install flask
python app.py
```

Open http://localhost:5000 in your browser.

## Project Structure

- main.py: Compiler pipeline entry point
- lexer.py: Tokenizer
- parser.py: Recursive descent parser
- semantic.py: Semantic checks
- optimizer.py: AST optimizations
- vm.py: Tree-walking VM
- game.adv: Sample program
- index.html, script.js, styles.css: Web UI

## Notes

- Source files use the .adv extension.
- If you add a new game file, run: `python main.py your_file.adv`.
