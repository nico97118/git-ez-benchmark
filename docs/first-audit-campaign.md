# First real model smoke campaign (explicitly opt-in)

The deterministic tests use scripted endpoints only. None of the commands below
that invoke real models were run during infrastructure qualification.

## Prepare the Linux executable

From the benchmark checkout, with a Go toolchain satisfying the pinned source:

```sh
scripts/bootstrap.sh
scripts/build-image.sh
scripts/build-image.sh --polyglot
mkdir -p local
# Independent clone: never change the maintainer's existing git-ez-go checkout.
git clone https://github.com/nico97118/git-ez.git local/git-ez-go-source
git -C local/git-ez-go-source checkout --detach a8fdaa10e78e5b883b2733447ec666307ae3619c
cd local/git-ez-go-source
python3 scripts/build.py --target linux/arm64 --version 0.1.0-audit-a8fdaa1 \
  --output ../audit-bin --evidence ../audit-build.json
cd ../..
```

Use `linux/amd64` instead for an AMD64 Docker engine. This is git-ez-go's existing
build script; binaries are built once, not per scenario. The schema source and
this build are the same commit. Preserve the build evidence and binary hash.

Copy `profiles.example.yaml` to ignored `profiles.local.yaml`. For the existing
`local-qwen` entry set `executable` to the **absolute** path of
`local/audit-bin/git-ez-linux-arm64`, select the exact locally installed model,
and preserve native Ollama settings appropriate to its context. The example
`host.docker.internal:11434/api/chat` works through Desktop/host-gateway mapping;
Ollama must listen on an interface reachable from Docker. Apply a firewall and
do not expose an unauthenticated listener publicly. Trusted non-loopback HTTP
requires explicit `allowInsecureHttp: true`. Match actual Ollama `num_ctx` to the
declared context capacity. Temperature zero/seed do not guarantee determinism.

First rerun offline qualification and confirm the planned **one** execution:

```sh
BENCH_DOCKER_TESTS=1 .venv/bin/python -m unittest discover -s tests -v
./bench qualify --all
./bench campaign campaigns/audit-smoke.yaml --dry-run
```

## Explicitly invoke the local model

```sh
./bench campaign campaigns/audit-smoke.yaml
```

This performs one merge of `003-concurrent-features`, whose hidden checks verify
both sorting and filtering behavior. After execution, use the printed campaign ID
and its `campaign.json` run link:

```sh
./bench report CAMPAIGN_ID --group-by model
./bench report CAMPAIGN_ID --json
./bench report RUN_ID --json
# Read the public imported summary and coverage in report JSON.
# Inspect detailed evidence privately, using EXECUTION_ID from resolution.audit:
cat results/RUN_ID/journals/ez/audits/EXECUTION_ID/report.json
git -c core.fsmonitor=false -c core.hooksPath=/dev/null \
  -C results/RUN_ID/repository status
./bench evaluate RUN_ID
```

Verify audit state/consistency, configured and observed model identities, token
coverage for each field, Git completion and independent functional checks. Partial
usage is a subtotal. Missing audit alone does not establish zero usage. Inspect
errors and the repository before increasing the sample.

## Initial corpus, then matched model comparisons

Prepare two ignored campaign files without invoking a model:

```sh
.venv/bin/python - <<'PY'
from pathlib import Path
import yaml
base = yaml.safe_load(Path('campaigns/example.yaml').read_text())
base['repetitions'] = 1
for profile, name in [('local-qwen', 'local'), ('remote-model-a', 'remote')]:
    definition = dict(base, name='audit-' + name, profiles=[profile])
    Path('local/corpus-' + name + '.yaml').write_text(yaml.safe_dump(definition))
PY
./bench campaign local/corpus-local.yaml --dry-run
./bench campaign local/corpus-remote.yaml --dry-run
```

Each selects **33** supported scenario-operation pairs, one repetition, one
profile. The local corpus invocation is:

```sh
./bench campaign local/corpus-local.yaml
```

For remote comparison, configure the ignored `remote-model-a` profile with the
chosen exact OpenRouter model, the same Linux executable, provider `openai`,
endpoint `https://openrouter.ai/api/v1/chat/completions` and runtime environment
variable name `OPENROUTER_API_KEY`. Supply its value privately in the environment,
never in YAML or command text. Keep relevant context/check/timeout/request-option
settings aligned where supported; differences are reported. Only after explicit
maintainer authorization for remote charges, invoke:

```sh
./bench campaign local/corpus-remote.yaml
./bench compare LOCAL_CAMPAIGN_ID REMOTE_CAMPAIGN_ID
```

One profile per side yields unambiguous repetition matching. Increase equal
repetitions only after checking compatibility and coverage. Audit availability
is not model quality, failed executions' resources remain visible, and no model
is automatically ranked. Cost/currency are unavailable in the pinned contract;
there is no enforceable monetary cap or estimate. A local endpoint may proxy a
billed backend, so locality is not proof of free execution.
