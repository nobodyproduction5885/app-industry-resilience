# Industry Resilience

**Application** · Source under review

Explore dependencies across US industries using selected public datasets.

[Current scope](docs/STATUS.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md)

## Try a small example

Start with [`src/application/public_data_pipeline.py`](src/application/public_data_pipeline.py).

Check which loader handles an intended dataset before fetching it. Record the publishing authority, vintage and transformations. Local API access defaults to loopback.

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
