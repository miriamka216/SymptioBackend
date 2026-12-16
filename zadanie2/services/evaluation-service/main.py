"""Evaluation Service – evaluácia jednej úlohy a porovnanie modelov podľa očakávaných výstupov."""

from shared.health import create_app

app = create_app("evaluation-service")
