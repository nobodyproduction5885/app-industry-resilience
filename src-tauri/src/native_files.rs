//! Narrow native Open/Save bridge for the trusted Industry Resilience webview.

use base64::{engine::general_purpose::STANDARD, Engine as _};
use serde::{Deserialize, Serialize};
use std::{
    fs::File,
    io::{Read, Take},
    path::{Component, Path},
};
use tauri::{State, WebviewWindow};

use crate::{authorize_native_caller, NativeAuthority, Runtime};

const MAX_IMPORT_BYTES: usize = 50 * 1024 * 1024;
const MAX_EXPORT_BYTES: usize = 100 * 1024 * 1024;
const MAX_EXPORT_BASE64_BYTES: usize = ((MAX_EXPORT_BYTES + 2) / 3) * 4;

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct NativeCsvSelection {
    name: String,
    content_base64: String,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct NativeSaveRequest {
    suggested_name: String,
    content_base64: String,
}

#[derive(Debug, Serialize)]
pub struct NativeSaveResult {
    saved: bool,
}

#[tauri::command]
pub async fn native_open_csv(
    window: WebviewWindow,
    authority: State<'_, NativeAuthority>,
    runtime: State<'_, Runtime>,
) -> Result<Option<NativeCsvSelection>, String> {
    authorize_native_caller(&window, &authority, &runtime)?;
    tauri::async_runtime::spawn_blocking(open_csv_blocking)
        .await
        .map_err(|_| "native CSV operation failed".to_string())?
}

#[tauri::command]
pub async fn native_save_artifact(
    window: WebviewWindow,
    authority: State<'_, NativeAuthority>,
    runtime: State<'_, Runtime>,
    request: NativeSaveRequest,
) -> Result<NativeSaveResult, String> {
    authorize_native_caller(&window, &authority, &runtime)?;
    tauri::async_runtime::spawn_blocking(move || save_artifact_blocking(request))
        .await
        .map_err(|_| "native export operation failed".to_string())?
}

fn open_csv_blocking() -> Result<Option<NativeCsvSelection>, String> {
    let Some(path) = rfd::FileDialog::new()
        .add_filter("CSV", &["csv"])
        .pick_file()
    else {
        return Ok(None);
    };

    let extension = path
        .extension()
        .and_then(|value| value.to_str())
        .unwrap_or_default();
    if !extension.eq_ignore_ascii_case("csv") {
        return Err("selected file is not a CSV".to_string());
    }

    let file = File::open(&path).map_err(|_| "selected CSV could not be read".to_string())?;
    let metadata = file
        .metadata()
        .map_err(|_| "selected CSV could not be read".to_string())?;
    if !metadata.is_file() || metadata.len() > MAX_IMPORT_BYTES as u64 {
        return Err("selected CSV is unavailable or exceeds the 50 MiB limit".to_string());
    }

    let bytes = read_bounded(file, MAX_IMPORT_BYTES)
        .map_err(|_| "selected CSV could not be read".to_string())?;
    Ok(Some(NativeCsvSelection {
        // Keep the owner's original filename/path outside the analytical API.
        name: "user-upload.csv".to_string(),
        content_base64: STANDARD.encode(bytes),
    }))
}

fn save_artifact_blocking(request: NativeSaveRequest) -> Result<NativeSaveResult, String> {
    let suggested = validate_suggested_name(&request.suggested_name)?;
    let bytes = decode_export_payload(&request.content_base64, MAX_EXPORT_BYTES)?;

    let extension = Path::new(&suggested)
        .extension()
        .and_then(|value| value.to_str())
        .ok_or_else(|| "export filename has no supported extension".to_string())?
        .to_ascii_lowercase();
    let (label, extensions): (&str, &[&str]) = match extension.as_str() {
        "csv" => ("CSV", &["csv"]),
        "json" => ("JSON", &["json"]),
        "xlsx" => ("Excel", &["xlsx"]),
        _ => return Err("export filename has an unsupported extension".to_string()),
    };

    let Some(path) = rfd::FileDialog::new()
        .set_file_name(&suggested)
        .add_filter(label, extensions)
        .save_file()
    else {
        return Ok(NativeSaveResult { saved: false });
    };

    std::fs::write(path, bytes).map_err(|_| "export file could not be written".to_string())?;
    Ok(NativeSaveResult { saved: true })
}

fn read_bounded<R: Read>(reader: R, max_bytes: usize) -> std::io::Result<Vec<u8>> {
    let mut limited: Take<R> = reader.take((max_bytes as u64) + 1);
    let mut bytes = Vec::with_capacity(max_bytes.min(1024 * 1024));
    limited.read_to_end(&mut bytes)?;
    if bytes.len() > max_bytes {
        return Err(std::io::Error::new(
            std::io::ErrorKind::InvalidData,
            "input exceeds bounded read limit",
        ));
    }
    Ok(bytes)
}

fn decode_export_payload(value: &str, max_bytes: usize) -> Result<Vec<u8>, String> {
    let encoded_limit = ((max_bytes + 2) / 3) * 4;
    if value.len() > encoded_limit || value.len() > MAX_EXPORT_BASE64_BYTES {
        return Err("export payload exceeds the 100 MiB limit".to_string());
    }
    let bytes = STANDARD
        .decode(value.as_bytes())
        .map_err(|_| "export payload is invalid".to_string())?;
    if bytes.len() > max_bytes {
        return Err("export payload exceeds the 100 MiB limit".to_string());
    }
    Ok(bytes)
}

fn validate_suggested_name(value: &str) -> Result<String, String> {
    let trimmed = value.trim();
    if trimmed.is_empty() || trimmed.len() > 180 {
        return Err("export filename is invalid".to_string());
    }
    let path = Path::new(trimmed);
    let mut components = path.components();
    if !matches!(components.next(), Some(Component::Normal(_))) || components.next().is_some() {
        return Err("export filename is invalid".to_string());
    }
    if trimmed.contains(['/', '\\', ':']) {
        return Err("export filename is invalid".to_string());
    }
    Ok(trimmed.to_string())
}

#[cfg(test)]
mod tests {
    use super::{
        decode_export_payload, read_bounded, save_artifact_blocking, validate_suggested_name,
        NativeSaveRequest, MAX_EXPORT_BASE64_BYTES, MAX_EXPORT_BYTES, MAX_IMPORT_BYTES,
    };
    use base64::{engine::general_purpose::STANDARD, Engine as _};
    use std::{
        cell::Cell,
        io::{Cursor, Read},
        rc::Rc,
    };

    #[test]
    fn accepts_supported_leaf_names() {
        for value in [
            "industry.csv",
            "industry.lineage.json",
            "industry resilience.xlsx",
        ] {
            assert_eq!(validate_suggested_name(value).unwrap(), value);
        }
    }

    #[test]
    fn rejects_path_like_names() {
        for value in [
            "",
            "../industry.csv",
            "folder/industry.csv",
            r"C:\\private\\industry.csv",
            "C:industry.csv",
        ] {
            assert!(validate_suggested_name(value).is_err(), "{value}");
        }
    }

    #[test]
    fn bounded_reader_rejects_growth_past_limit() {
        assert_eq!(
            read_bounded(Cursor::new(b"abcd".to_vec()), 4).unwrap(),
            b"abcd"
        );
        assert!(read_bounded(Cursor::new(b"abcde".to_vec()), 4).is_err());
    }

    #[test]
    fn export_decode_rejects_encoded_input_before_unbounded_allocation() {
        let allowed = STANDARD.encode(b"abcd");
        assert_eq!(decode_export_payload(&allowed, 4).unwrap(), b"abcd");

        let oversized = STANDARD.encode(b"abcde");
        assert!(decode_export_payload(&oversized, 4).is_err());
        assert!(decode_export_payload("not base64!", 100).is_err());
    }

    #[test]
    fn endless_input_stops_after_import_limit_plus_one() {
        struct EndlessInput(Rc<Cell<usize>>);
        impl Read for EndlessInput {
            fn read(&mut self, buffer: &mut [u8]) -> std::io::Result<usize> {
                buffer.fill(b'x');
                self.0.set(self.0.get() + buffer.len());
                Ok(buffer.len())
            }
        }
        let consumed = Rc::new(Cell::new(0));
        let error = read_bounded(EndlessInput(consumed.clone()), MAX_IMPORT_BYTES).unwrap_err();
        assert_eq!(error.kind(), std::io::ErrorKind::InvalidData);
        assert_eq!(consumed.get(), MAX_IMPORT_BYTES + 1);
    }

    #[test]
    fn export_encoded_ceiling_is_checked_before_decoding() {
        let value = "?".repeat(MAX_EXPORT_BASE64_BYTES + 1);
        assert_eq!(
            decode_export_payload(&value, MAX_EXPORT_BYTES).unwrap_err(),
            "export payload exceeds the 100 MiB limit"
        );
    }

    #[test]
    fn export_decoded_ceiling_rejects_one_extra_byte_with_valid_encoded_length() {
        let value = STANDARD.encode(vec![b'x'; MAX_EXPORT_BYTES + 1]);
        assert_eq!(value.len(), MAX_EXPORT_BASE64_BYTES);
        assert_eq!(
            decode_export_payload(&value, MAX_EXPORT_BYTES).unwrap_err(),
            "export payload exceeds the 100 MiB limit"
        );
    }

    #[test]
    fn unsupported_export_extension_is_rejected_without_a_dialog() {
        let error = save_artifact_blocking(NativeSaveRequest {
            suggested_name: "synthetic.exe".into(),
            content_base64: STANDARD.encode(b"synthetic"),
        })
        .unwrap_err();
        assert_eq!(error, "export filename has an unsupported extension");
    }
}
