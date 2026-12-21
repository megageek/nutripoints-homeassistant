#!/usr/bin/env bash

set -euo pipefail

contract_version=$(tail -n 1 contract-version.txt)
contract_tag="v${contract_version}"
contract_asset="nutripoints_api_contracts-${contract_version}-py3-none-any.whl"

if [[ -n ${NUTRIPOINTS_CONTRACT_WHEEL:-} ]]; then
    log_header "Installing local Nutri Points API contract"
    uv pip install "${NUTRIPOINTS_CONTRACT_WHEEL}"
else
    contract_temp_dir=$(mktemp -d)
    trap 'rm -rf "${contract_temp_dir}"' EXIT

    log_header "Verifying Nutri Points API contract ${contract_version}"
    if [[ -z ${GH_TOKEN:-} && -n ${GITHUB_TOKEN:-} ]]; then
        export GH_TOKEN="${GITHUB_TOKEN}"
    fi

    contract_download_attempts=3
    contract_download_delay=2
    contract_downloaded=false
    for ((attempt = 1; attempt <= contract_download_attempts; attempt++)); do
        if gh release download "${contract_tag}" \
            --repo megageek/nutripoints-api-contracts \
            --pattern "${contract_asset}" --pattern SHA256SUMS \
            --dir "${contract_temp_dir}"; then
            contract_downloaded=true
            break
        fi
        if ((attempt < contract_download_attempts)); then
            log_warning "Contract download failed (attempt ${attempt}/${contract_download_attempts}) - retrying in ${contract_download_delay}s..."
            sleep "${contract_download_delay}"
            contract_download_delay=$((contract_download_delay * 2))
        fi
    done
    if [[ ${contract_downloaded} != "true" ]]; then
        log_error "Contract download failed after ${contract_download_attempts} attempts"
        exit 1
    fi
    (
        cd "${contract_temp_dir}"
        sha256sum --check --strict SHA256SUMS
    )
    uv pip install "${contract_temp_dir}/${contract_asset}"
fi
