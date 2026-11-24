fn main() {
    println!("cargo:rustc-env=FIRMWARE_VERSION={}", firmware_version());
    // Zonder deze regel hergebruikt cargo oude FIRMWARE_VERSION
    println!("cargo:rerun-if-env-changed=FIRMWARE_VERSION");
    embuild::espidf::sysenv::output();
}

/// build.sh geeft de versie mee; in de container is geen .git.
fn firmware_version() -> String {
    std::env::var("FIRMWARE_VERSION")
        .ok()
        .filter(|v| !v.trim().is_empty())
        .unwrap_or_else(|| "dev".into())
}
