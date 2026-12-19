# Installation and execution profiles

Use a source checkout; run the commands below from its root. The CLI needs the
checkout's schemas, scenarios and scripts, so installing only the Python package
is not a supported distribution method.

Install Python 3.11+, Git 2.38+ and Docker Engine/Desktop. On macOS enable Docker
Desktop's Linux VM and share the checkout and executable locations. On Linux,
use a daemon accessible to your account; scripts do not invoke sudo. Run:

```sh
scripts/bootstrap.sh
scripts/build-image.sh
scripts/build-image.sh --polyglot  # required for the complete current corpus
cp -n profiles.example.yaml profiles.local.yaml
```

Bootstrap installs pinned resolved Python dependencies into `.venv`. The only
direct dependencies are PyYAML (safe declarative parsing) and jsonschema (the same
contracts used by users and the engine). The image uses standard-library Python
tests and basic C development tools, with no hidden tests or solutions baked in.
The optional `git-ez-benchmark:polyglot-1` image adds Node.js, TypeScript, Jinja2,
six, Go, Java, PHP and Mono C#. Build the foundation first, then use `--polyglot`;
this reuses the existing foundation instead of silently replacing its image.
Scenarios 011–017 and 021–023 use this image for resolution and evaluation.
Rebuild it with `scripts/build-image.sh --polyglot` if it predates the addition
of six 1.17.0 for `022-run-length-streams`. Neither image contains hidden assets.
All toolchain installation happens during image construction. Scenario runtime
and qualification need no npm, Maven, Composer, NuGet or Go-module downloads.
See [the corpus guide](corpus.md) for versions and limitations.

For an LLM API signed by a private or corporate CA, build the foundation with a
PEM bundle containing the trusted CA certificates, then rebuild the polyglot image:

```sh
scripts/build-image.sh --ca-bundle /absolute/path/to/ca-bundle.pem
scripts/build-image.sh --polyglot
```

The bundle may contain multiple certificates. They are added to the system trust
store alongside the public CAs, so git-ez-go verifies HTTPS using the installed
certificates. No host certificate environment variables need forwarding. Only
the certificates enter a temporary build context; the source bundle is not
copied into the checkout. Do not include private keys. Rebuild both images when
the CA changes; building the foundation without `--ca-bundle` restores the default
public trust store. The resulting image identity is recorded in benchmark runs.

This project targets the current **git-ez-go** CLI, not the legacy Python project.
Use a build with proposal checks and compact execution reports v2, as in
[git-ez PR #55](https://github.com/nico97118/git-ez/pull/55).
See the [pinned revision](../schemas/vendor/git-ez/provenance.json) and
[audit contract](audit-observability.md).

Supply a released Linux executable or cross-compile in a separate git-ez-go
checkout, following its own toolchain instructions. For example, from that
checkout (not from this repository):

```sh
CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -trimpath -o /tmp/git-ez-linux-arm64 ./cmd/git-ez
# Use GOARCH=amd64 on an AMD64 Docker engine.
```

Set `executable` to an absolute path with execute permission. The ELF architecture
must match the selected image (`arm64` or `amd64`); Mach-O is rejected. Version
output and exact SHA-256 are retained. Linux-compatible scripts are accepted for
explicit deterministic test doubles/wrappers and recorded as `kind: script`.
No executable is silently downloaded, rebuilt or substituted. Multiple profiles
can point to different binaries, built once and reused across scenarios.

The ignored `profiles.local.yaml` has a single `profiles` list; see
`profiles.example.yaml` and `schemas/profile.schema.json`. A profile contains
`name`, `executable`, `provider` (`ollama` or `openai`), `model`, optional `endpoint`,
`credential_env`, native public `settings`, a visible-project `check` argv,
`timeout` and optional Docker `network` (default bridge). Settings are passed
through native `git config ez.KEY` without a second LLM abstraction. Objects are
serialized as JSON for settings such as `requestOptions`. The benchmark quotes
check arguments individually before passing one shell command to git-ez.
Use a visible check only if it applies at every assisted conflict stop.
Git-ez may send its diagnostic to the model. Keep hidden tests separate.
Configuration errors from git-ez remain visible. API keys and runtime-control environment names are
rejected in profiles. Use `credential_env`, never an inline key, URL credential,
query token or key in a requestOptions object. No dotenv file is loaded.

## Local Ollama

The example uses git-ez's native Ollama provider and an exact model ID. The
container reaches the host using `host.docker.internal`, supplied with Docker's
host-gateway mapping on Linux and available on Docker Desktop. Ollama must listen
on a reachable interface (its default loopback binding may be insufficient,
especially on Linux). Configure its bind/firewall intentionally; do not expose
an unauthenticated server publicly. Set `allowInsecureHttp: true` explicitly for
a trusted non-loopback HTTP endpoint. `num_ctx` should agree with git-ez's declared
`modelContextTokens`. Keep tokens out of endpoints. Anonymous local servers need
no credential variable. Native Ollama and OpenAI-compatible Ollama routes are
different profiles; record the chosen route.

## OpenRouter and remote providers

Use `provider: openai`, endpoint
`https://openrouter.ai/api/v1/chat/completions`, the exact model identifier,
`credential_env: OPENROUTER_API_KEY`, and git-ez's documented native request
options. The example clears `max_completion_tokens` and sets `max_tokens`.
Export credentials privately at runtime. Only the selected variable is forwarded,
never the host environment or credential files. The endpoint must be HTTP(S)
without userinfo/query/fragment. Check model/tool compatibility separately;
reasoning replay support varies across models in git-ez-go's current adapter.

If a VPN makes the provider reachable only through the host network, explicitly
set `network: host` in that profile. This gives the resolution container access
to host networking and requires Docker host networking support. Keep the
provider endpoint as seen from the host. Evaluation still runs with
`network: none`.

Running `./bench run` without `--dry-run` authorizes the benchmark to
invoke the selected model and may incur charges. There is no automatic remote
probe and no paid request in bootstrap, qualification or infrastructure tests.
A dry run parses profiles and expands the matrix without inspecting executables,
starting containers, preparing scenarios or contacting any model.

## Troubleshooting

- Docker permission/daemon errors: verify `docker info`; start Desktop or fix
  account access. The benchmark records infrastructure errors; it cannot grant
  daemon access itself.
- Missing image: run `scripts/build-image.sh`, then `scripts/build-image.sh --polyglot`
  for scenarios 011–017 and 021–023; runtime uses `--pull=never`.
- Bind-mount errors: use paths shared with Desktop, without commas. Executable
  and repository ownership must allow the host UID to write/read respectively.
- `exec format error`: choose a Linux binary matching the Docker image, not the
  macOS executable. Native ARM64 is recommended on Apple Silicon.
- Provider connection refused: verify binding and host-gateway reachability;
  localhost inside Docker denotes the container. Check native git-ez settings.
- Existing manual workspace: use `reset`, with the desired operation, to replace
  it completely. Automated runs always allocate a unique directory.
- Evaluation ERROR: inspect the particular immutable evaluation record's error,
  stderr, image identity and check contract, independently of functional FAIL.
