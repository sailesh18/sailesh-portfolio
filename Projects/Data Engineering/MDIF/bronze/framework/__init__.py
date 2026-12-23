"""MDIF Bronze layer framework.

Bronze is itself a two-step pipeline:
    landing     -> convert any source format to CSV files in the landing volume
    raw-trusted -> read landing CSV, enforce data types and snake_case column
                   names, write Delta files in the raw-trusted volume

All behavior is driven by JSON metadata under bronze/metadata/.
"""
