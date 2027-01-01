# Reporting a security issue

Please contact the maintainer privately at the author email in `pyproject.toml`.
Do not post a public issue containing credentials, command output, configuration
files or logs. Use dummy values in a minimal reproduction. Include your OS,
Python version, `fnox-py` version, native `fnox` version and installation method.

For issues in the native executable, follow [upstream fnox’s security policy](https://github.com/jdx/fnox/security/policy).

## Handling output

`get`, `export_json`, `lease_create` and `run` can return real credentials.
Treat result and exception attributes as sensitive, including command arguments.
The wrapper omits these from default result and command-error representations;
this does not redact CLI passthrough, explicit attribute access, serialized
objects or debugger locals. Use only trusted configurations and executables.
