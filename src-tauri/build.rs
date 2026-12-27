fn main() {
    tauri_build::try_build(
        tauri_build::Attributes::new().app_manifest(
            tauri_build::AppManifest::new()
                .commands(&["native_open_csv", "native_save_artifact"]),
        ),
    )
    .expect("failed to configure Tauri build");
}
