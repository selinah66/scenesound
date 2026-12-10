"""Small, shared contract for audio-version details stored in Firestore."""

FIELDS = {
    "mood": 80,
    "version_name": 100,
    "parent_version_id": 200,
    "feedback": 10000,
    "generation_id": 200,
    "attempt_id": 200,
    "edit_id": 120,
}


def validate_metadata(metadata):
    """Only allow bounded descriptive fields, never ownership or storage paths."""
    if metadata is None:
        return {}
    if not isinstance(metadata, dict) or set(metadata) - set(FIELDS):
        raise ValueError("Use only the supported audio-version detail fields.")
    clean = {}
    for field, value in metadata.items():
        if value is None:
            continue
        if not isinstance(value, str) or len(value) > FIELDS[field]:
            raise ValueError(f"{field} must be text of at most {FIELDS[field]} characters.")
        value = value.strip()
        if field == "version_name" and not value:
            raise ValueError("Enter a version name before saving.")
        clean[field] = value
    return clean


def version_metadata(result):
    """Adapt generation jobs, UI versions and saved records to the same fields.

    Missing legacy fields stay absent; this avoids erasing existing details when
    older callers save the same recording again.
    """
    details = {field: result[field] for field in FIELDS if result.get(field) is not None}
    if result.get("name"):
        details["version_name"] = result["name"]
    signature = result.get("signature") or ()
    if not details.get("mood") and len(signature) > 1:
        details["mood"] = signature[1]
    if not details.get("generation_id") and result.get("provider_id"):
        details["generation_id"] = result["provider_id"]
    if "parent_version_id" not in details and result.get("parent_version") is not None:
        details["parent_version_id"] = str(result["parent_version"])
    return validate_metadata(details)
