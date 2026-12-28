# Databricks notebook source
"""Stdout logger used by every MDIF component. Job tasks capture stdout, so
plain stdout logging shows up in the run logs without any extra setup."""

# COMMAND ----------
import logging
import sys

_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
# COMMAND ----------


def get_logger(name: str = "mdif", level: int = logging.INFO) -> logging.Logger:
    """Return a configured logger that writes to stdout."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter(_FORMAT))
        logger.addHandler(handler)
        logger.setLevel(level)
        logger.propagate = False
    return logger
