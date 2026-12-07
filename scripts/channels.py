#!/usr/bin/env python3
"""Bundle convenience entrypoint; installed Dream uses dream/channels.py directly."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'dream'))
from channels import main  # noqa: E402

if __name__ == '__main__':
    main()
