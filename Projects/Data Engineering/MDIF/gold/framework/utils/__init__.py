# Databricks notebook source
"""Gold layer utilities: logging, metadata reading, table writers and audit logging."""

# COMMAND ----------
from .logger import get_logger

__all__ = ["get_logger"]
