#!/usr/bin/env bash
# Launcher for Pokedex (Pokémon Quetzal Companion)
cd /home/vibecoder/Projects || exit 1
nohup python3 quetzal_companion.py "$@" > /dev/null 2>&1 &
