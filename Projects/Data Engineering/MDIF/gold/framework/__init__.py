"""MDIF Gold layer framework.

Gold builds reporting tables: each report is a SQL SELECT defined in its
metadata JSON, materialized into a Unity Catalog table (overwrite by default,
or merge with merge_keys). All behavior is driven by JSON metadata under
gold/metadata/.
"""
