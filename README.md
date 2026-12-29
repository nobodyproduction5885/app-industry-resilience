# Industry Resilience

Compare how much of an industryâ€™s output goes toward materials, then test what happens when input costs rise. A local Python API calculates the results for the React dashboard.

**Nobody Production** · Travis William Jones · Application under review

[Current scope](docs/STATUS.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [License](LICENSE)

![Food manufacturing and machinery manufacturing side by side, with materials shares of 61.1% and 45.0%](docs/portfolio/preview.png)

*The bundled 2021 example uses eight fictional records. The local API can report warnings about configuration or optional services while serving the sample. Industry Pulse requires a separate snapshot.*

## Which industry spends more of its output on materials?

1. Install `requirements.txt` in a clean Python environment and start `python src/scripts/run_api.py` from the repository root. After installing the frontend dependencies below, run `npm run dev` from `frontend` in a second terminal.
2. Open the local URL and choose **Compare**. Select **311 Â· Food Manufacturing** and **333 Â· Machinery Manufacturing**. The sample shows materials shares of **61.1%** and **45.0%**.
3. Read the [worked scenario](docs/INDUSTRY_SHOCK_CASE_STUDY.md). With output down 10% and materials cost up 8%, the food manufacturing share reaches **73.36%**. The [two-case brief](docs/pilots/SAMPLE_COST_EXPOSURE_BRIEF_NAICS_311.md) tests a second assumption.

Check the [sample inputs](data/sample_industries.csv) and [scenario calculations](src/application/scenario_planner.py). For public data, check the [loader](src/application/public_data_pipeline.py), publishing authority, year and transformations before drawing conclusions.

## Scope and data

Dataset listings include entries without an implemented loader. Check the selected source and date before interpreting results. Keep the API on loopback for local use.

Use fictional inputs in a separate workspace. Keep credentials, personal data, exports and backups outside the checkout.

## Check the source

Use Node 24.18 or a compatible later 24.x release and npm. See [package scripts](frontend/package.json) for the available checks. Start in a clean checkout at the repository root.

```sh
cd frontend
npm ci --ignore-scripts
npm run build
```

From the root, inspect `python src/scripts/run_api.py --help` after installing Python dependencies. The container listens internally on its container network. Publish ports only to loopback for local testing.

These checks cover selected components. See [validation boundaries](docs/STATUS.md) before using the results to assess a release.

## License

[Apache-2.0](LICENSE) applies to the original project material. Third-party components retain their own terms.
