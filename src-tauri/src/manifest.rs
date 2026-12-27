use std::{
    collections::{BTreeMap, BTreeSet},
    fs::{self, File},
    io::{BufReader, Read},
    path::{Component, Path, PathBuf},
};

use serde::Deserialize;
use sha2::{Digest, Sha256};
use thiserror::Error;

pub const MANIFEST_FILENAME: &str = "runtime-manifest.json";
const MAX_MANIFEST_BYTES: u64 = 2 * 1024 * 1024;
const MAX_FILES: usize = 20_000;

#[derive(Debug, Error)]
pub enum ManifestError {
    #[error("runtime manifest is unavailable")]
    Unavailable,
    #[error("runtime manifest is malformed")]
    Malformed,
    #[error("runtime manifest version is unsupported")]
    UnsupportedVersion,
    #[error("runtime manifest contains an unsafe path")]
    UnsafePath,
    #[error("runtime manifest contains a duplicate path")]
    DuplicatePath,
    #[error("runtime manifest does not match installed files")]
    Mismatch,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RuntimeManifest {
    pub schema: u32,
    pub product_version: String,
    pub python_version: String,
    pub source_commit: String,
    pub requirements_sha256: String,
    pub desktop_build_requirements_sha256: String,
    pub frontend_lock_sha256: String,
    pub pyinstaller_version: String,
    pub files: Vec<RuntimeFile>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RuntimeFile {
    pub path: String,
    pub size: u64,
    pub sha256: String,
}

#[derive(Debug, Clone)]
pub struct VerifiedRuntime {
    pub root: PathBuf,
    pub executable: PathBuf,
    pub manifest_sha256: String,
    pub source_commit: String,
}

pub fn verify_runtime(root: &Path) -> Result<VerifiedRuntime, ManifestError> {
    let manifest_path = root.join(MANIFEST_FILENAME);
    let metadata = fs::metadata(&manifest_path).map_err(|_| ManifestError::Unavailable)?;
    if !metadata.is_file() || metadata.len() == 0 || metadata.len() > MAX_MANIFEST_BYTES {
        return Err(ManifestError::Malformed);
    }
    let bytes = fs::read(&manifest_path).map_err(|_| ManifestError::Unavailable)?;
    let manifest: RuntimeManifest =
        serde_json::from_slice(&bytes).map_err(|_| ManifestError::Malformed)?;
    if manifest.schema != 1 {
        return Err(ManifestError::UnsupportedVersion);
    }
    validate_metadata(&manifest)?;
    if manifest.files.is_empty() || manifest.files.len() > MAX_FILES {
        return Err(ManifestError::Malformed);
    }

    let mut expected = BTreeMap::new();
    for entry in &manifest.files {
        let relative = safe_relative_path(&entry.path)?;
        if !is_sha256(&entry.sha256) {
            return Err(ManifestError::Malformed);
        }
        if expected.insert(relative, entry).is_some() {
            return Err(ManifestError::DuplicatePath);
        }
    }

    let actual = collect_files(root)?;
    let expected_paths: BTreeSet<_> = expected.keys().cloned().collect();
    if actual != expected_paths {
        return Err(ManifestError::Mismatch);
    }
    for (relative, entry) in expected {
        let path = root.join(&relative);
        let file_metadata = fs::metadata(&path).map_err(|_| ManifestError::Mismatch)?;
        if !file_metadata.is_file() || file_metadata.len() != entry.size {
            return Err(ManifestError::Mismatch);
        }
        if sha256_file(&path)? != entry.sha256 {
            return Err(ManifestError::Mismatch);
        }
    }

    let executable = root.join(if cfg!(windows) {
        "industry-resilience-backend.exe"
    } else {
        "industry-resilience-backend"
    });
    if !executable.is_file() {
        return Err(ManifestError::Mismatch);
    }

    Ok(VerifiedRuntime {
        root: root.to_path_buf(),
        executable,
        manifest_sha256: hex::encode(Sha256::digest(&bytes)),
        source_commit: manifest.source_commit,
    })
}

fn validate_metadata(manifest: &RuntimeManifest) -> Result<(), ManifestError> {
    if manifest.product_version.is_empty()
        || manifest.product_version.len() > 64
        || manifest.python_version.is_empty()
        || manifest.python_version.len() > 64
        || manifest.pyinstaller_version.is_empty()
        || manifest.pyinstaller_version.len() > 64
        || manifest.source_commit.len() != 40
        || !manifest
            .source_commit
            .bytes()
            .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
        || !is_sha256(&manifest.requirements_sha256)
        || !is_sha256(&manifest.desktop_build_requirements_sha256)
        || !is_sha256(&manifest.frontend_lock_sha256)
    {
        return Err(ManifestError::Malformed);
    }
    Ok(())
}

fn collect_files(root: &Path) -> Result<BTreeSet<PathBuf>, ManifestError> {
    let mut files = BTreeSet::new();
    let mut pending = vec![root.to_path_buf()];
    while let Some(directory) = pending.pop() {
        for entry in fs::read_dir(directory).map_err(|_| ManifestError::Mismatch)? {
            let entry = entry.map_err(|_| ManifestError::Mismatch)?;
            let file_type = entry.file_type().map_err(|_| ManifestError::Mismatch)?;
            if file_type.is_symlink() {
                return Err(ManifestError::Mismatch);
            }
            if file_type.is_dir() {
                pending.push(entry.path());
            } else if file_type.is_file() {
                let relative = entry
                    .path()
                    .strip_prefix(root)
                    .map_err(|_| ManifestError::Mismatch)?
                    .to_path_buf();
                if relative != Path::new(MANIFEST_FILENAME) {
                    files.insert(relative);
                }
            } else {
                return Err(ManifestError::Mismatch);
            }
            if files.len() > MAX_FILES {
                return Err(ManifestError::Mismatch);
            }
        }
    }
    Ok(files)
}

fn safe_relative_path(value: &str) -> Result<PathBuf, ManifestError> {
    if value.is_empty() || value.len() > 1024 || value.contains('\\') || value.starts_with('/') {
        return Err(ManifestError::UnsafePath);
    }
    let path = Path::new(value);
    if path
        .components()
        .any(|component| !matches!(component, Component::Normal(_)))
    {
        return Err(ManifestError::UnsafePath);
    }
    if path.to_string_lossy().replace('\\', "/") != value {
        return Err(ManifestError::UnsafePath);
    }
    Ok(path.to_path_buf())
}

fn is_sha256(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
}

fn sha256_file(path: &Path) -> Result<String, ManifestError> {
    let file = File::open(path).map_err(|_| ManifestError::Mismatch)?;
    let mut reader = BufReader::new(file);
    let mut digest = Sha256::new();
    let mut buffer = [0_u8; 64 * 1024];
    loop {
        let count = reader
            .read(&mut buffer)
            .map_err(|_| ManifestError::Mismatch)?;
        if count == 0 {
            break;
        }
        digest.update(&buffer[..count]);
    }
    Ok(hex::encode(digest.finalize()))
}

#[cfg(test)]
mod tests {
    use super::safe_relative_path;

    #[test]
    fn rejects_unsafe_paths() {
        for value in ["../runtime.exe", "/absolute.exe", "a\\b.exe", "a/../b.exe", ""] {
            assert!(safe_relative_path(value).is_err(), "{value}");
        }
    }

    #[test]
    fn accepts_normalized_relative_paths() {
        assert_eq!(
            safe_relative_path("_internal/runtime.dll").unwrap(),
            std::path::Path::new("_internal/runtime.dll")
        );
    }
}
