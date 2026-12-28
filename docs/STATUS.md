# Industry Resilience · Current scope

Explore dependencies across US industries using selected public datasets.

Dataset listings include entries without an implemented loader. Check the selected source and date before interpreting results. Keep the API on loopback for local use.

## Validation boundaries

Start with the [source instructions](../README.md) and the [example or implementation](../src/application/public_data_pipeline.py). Compare the observed result with the expected behavior before relying on it.

From the root, inspect `python src/scripts/run_api.py --help` after installing Python dependencies. The container listens internally on its container network. Publish ports only to loopback for local testing.

Run `python scripts/check-public-source.py` with Python 3.10 or later for an offline link and inventory check. It does not install dependencies, start a service or validate application behavior.

## Roadmap and limits

The status labels below come from source or project notes. A TODO records an idea without a delivery date or commitment.

- **Source TODO** · Cache parsed URLs on disk to avoid reparsing large lists on every process start once configuration hot-reload lands. [Source](../src/core/config.py)
- **Limited** · The catalog can include datasets without working loaders. [Source](../src/application/public_data_pipeline.py)

## Test references

- [`tests/test_adapter_contract_validation.py`](../tests/test_adapter_contract_validation.py)
- [`tests/test_adapters_aies.py`](../tests/test_adapters_aies.py)
- [`tests/test_adapters_bea.py`](../tests/test_adapters_bea.py)

## Reporting results

Record the commit, operating system, tool versions, exact command and observed output. Distinguish source checks from interactive use, installation and release qualification. Mark checks that require unavailable inputs as unverified.
