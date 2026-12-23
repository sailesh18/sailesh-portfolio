"""MDIF Silver layer framework.

Silver reads the Bronze raw-trusted Delta (volume paths) and does data
modelling: derived columns, dedupe, DQ rules, merge into curated Unity
Catalog tables. All behavior is driven by JSON metadata under
silver/metadata/.
"""
