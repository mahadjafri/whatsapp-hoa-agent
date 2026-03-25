#!/usr/bin/env python
"""
Simple launcher script for the WhatsApp HOA Payment Bot
Run this from the project root: python start_bot.py
"""
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Run the bot
if __name__ == '__main__':
    from src.main import main
    main()
