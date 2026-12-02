"""Generate config-file defaults from the dataclass schemas a project loads.

``importing`` executes the project's modules, ``resolver`` reads expressions from
their AST without running them, ``entry_points`` recognises the dature calls,
``discovery`` finds the schemas and the source options they are loaded with,
``tree`` builds their default values, ``naming`` renames the keys the way the
loader reads them, ``writers`` serializes the result, and ``generate`` ties the
pieces together for ``dature generate-defaults``.
"""
