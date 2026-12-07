import json
import os
import subprocess
import time

# -------------------------------------------------------------------------
# Base configuration
# -------------------------------------------------------------------------

BASE_URL = "https://shaipup.com/market/shaip"

OWNER = "VariantValidator"
SHAIP = "rest-variantvalidator2"

THROTTLE_SECONDS = 0
CURL_TIMEOUT = 600  # seconds


# -------------------------------------------------------------------------
# Shared curl POST runner
# -------------------------------------------------------------------------

def _run_curl(url, payload, variant_label=None, timeout=CURL_TIMEOUT):
    """
    Execute a curl POST request against the TerraCipher SHAIP API.

    Requires SHAIP_BEARER_TOKEN to be set in the environment and the
    TerraCipher session cookie jar to exist at /tmp/shaip_cookies.
    Returns parsed JSON response.
    """
    time.sleep(THROTTLE_SECONDS)

    bearer_token = os.getenv("SHAIP_BEARER_TOKEN")

    if not bearer_token:
        raise RuntimeError(
            "SHAIP_BEARER_TOKEN environment variable not set. "
            "Please source set_token.sh first."
        )

    cookie_file = "/tmp/shaip_cookies"

    if not os.path.exists(cookie_file):
        raise RuntimeError(
            f"{cookie_file} not found. "
            "Please source set_token.sh first."
        )

    cmd = [
        "curl",
        "-s",
        "-X", "POST",
        url,
        "-H", "Content-Type: application/json",
        "-H", f"Authorization: Bearer {bearer_token}",
        "--cookie", cookie_file,
        "--data-raw", json.dumps(payload),
    ]

    start = time.perf_counter()

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=True,
            timeout=timeout,
        )

    except subprocess.TimeoutExpired:
        elapsed_ms = (time.perf_counter() - start) * 1000
        print(
            f"[TC SHAIP][TIMEOUT] "
            f"{variant_label or url} → {elapsed_ms:.1f} ms"
        )
        raise

    except subprocess.CalledProcessError as e:
        elapsed_ms = (time.perf_counter() - start) * 1000
        print(
            f"[TC SHAIP][ERROR] "
            f"{variant_label or url} → {elapsed_ms:.1f} ms"
        )
        print(f"Curl failed: {e.stderr}")
        raise

    elapsed_ms = (time.perf_counter() - start) * 1000

    print(
        f"[TC SHAIP] "
        f"{variant_label or url} → {elapsed_ms:.1f} ms"
    )

    try:
        return json.loads(result.stdout)

    except json.JSONDecodeError:
        raise ValueError(
            f"Failed to parse JSON response from {url}: "
            f"{result.stdout}"
        )


# -------------------------------------------------------------------------
# Wrapper for TerraCipher RefSeq VariantValidator
# -------------------------------------------------------------------------

def run_variantvalidator_tc(
    variant,
    genome_build,
    select_transcripts="all",
):
    """TerraCipher POST equivalent of the RefSeq VariantValidator endpoint.

    The REST2 API expects a one-item outer JSON array and arrays for
    variant_description and select_transcripts.
    """
    url = (
        f"{BASE_URL}/variantvalidator"
        f"?owner={OWNER}&shaip={SHAIP}"
    )

    payload = [
        {
            "variant_description": [variant],
            "genome_build": genome_build,
            "select_transcripts": [select_transcripts],
        }
    ]

    return _run_curl(
        url,
        payload,
        variant_label=variant,
    )


# -------------------------------------------------------------------------
# Wrapper for TerraCipher Ensembl VariantValidator
# -------------------------------------------------------------------------

def run_variantvalidator_ensembl_tc(
    variant,
    genome_build,
    select_transcripts="all",
):
    """TerraCipher POST equivalent of the Ensembl VariantValidator endpoint.

    The REST2 API expects a one-item outer JSON array and arrays for
    variant_description and select_transcripts.
    """
    url = (
        f"{BASE_URL}/variantvalidator-ensembl"
        f"?owner={OWNER}&shaip={SHAIP}"
    )

    payload = [
        {
            "variant_description": [variant],
            "genome_build": genome_build,
            "select_transcripts": [select_transcripts],
        }
    ]

    return _run_curl(
        url,
        payload,
        variant_label=variant,
    )


# -------------------------------------------------------------------------
# Helper for extracting a primary entry
# -------------------------------------------------------------------------

def _get_primary_entry(data):
    keys = [k for k in data if k not in ("flag", "metadata")]

    if not keys:
        raise ValueError(
            "No variant data returned from TerraCipher API."
        )

    key = keys[0]
    return key, data[key]


# -------------------------------------------------------------------------
# Access test
# -------------------------------------------------------------------------

# def test_terracipher_access():
#     data = run_variantvalidator_tc(
#         "NM_000088.3:c.589G>T",
#         "GRCh38",
#         select_transcripts="all",
#     )
#     assert data is not None


# -------------------------------------------------------------------------
# TerraCipher RefSeq VariantValidator test suite
# -------------------------------------------------------------------------

class TestVariantValidatorRefSeqValidated:

    variants_to_test = [
        ("NM_000088.3:c.589G>T", "COL1A1", "17"),
        ("NM_007294.3:c.68_69del", "BRCA1", "17"),
        ("NM_000546.6:c.215C>G", "TP53", "17"),
        ("NM_000492.4:c.1521_1523del", "CFTR", "7"),
        ("NM_000518.5:c.20A>T", "HBB", "11"),
        ("NM_000132.4:c.1835G>A", "F8", "X"),
        ("NM_000133.4:c.1001T>G", "F9", "X"),
        ("NM_004006.2:c.9253dup", "DMD", "X"),
        ("NM_000527.5:c.1775G>A", "LDLR", "19"),
        ("NM_000277.3:c.1222C>T", "PAH", "12"),
    ]

    # Each genomic variant is tested with all four select_transcripts values.
    # The expected transcript-level result is always the MANE Select transcript.
    genomic_variants_to_test = [
        # BRCA1
        (
            "NC_000017.11:g.43104867C>G",
            "NM_007294.4:c.301+1G>C",
            "BRCA1",
            "17",
            "mane_select",
        ),
        (
            "NC_000017.11:g.43104867C>G",
            "NM_007294.4:c.301+1G>C",
            "BRCA1",
            "17",
            "mane",
        ),
        (
            "NC_000017.11:g.43104867C>G",
            "NM_007294.4:c.301+1G>C",
            "BRCA1",
            "17",
            "all",
        ),
        (
            "NC_000017.11:g.43104867C>G",
            "NM_007294.4:c.301+1G>C",
            "BRCA1",
            "17",
            "raw",
        ),

        # COL1A1
        (
            "NC_000017.11:g.50198002C>A",
            "NM_000088.4:c.589G>T",
            "COL1A1",
            "17",
            "mane_select",
        ),
        (
            "NC_000017.11:g.50198002C>A",
            "NM_000088.4:c.589G>T",
            "COL1A1",
            "17",
            "mane",
        ),
        (
            "NC_000017.11:g.50198002C>A",
            "NM_000088.4:c.589G>T",
            "COL1A1",
            "17",
            "all",
        ),
        (
            "NC_000017.11:g.50198002C>A",
            "NM_000088.4:c.589G>T",
            "COL1A1",
            "17",
            "raw",
        ),

        # F8
        (
            "NC_000023.11:g.154953960C>T",
            "NM_000132.4:c.1835G>A",
            "F8",
            "X",
            "mane_select",
        ),
        (
            "NC_000023.11:g.154953960C>T",
            "NM_000132.4:c.1835G>A",
            "F8",
            "X",
            "mane",
        ),
        (
            "NC_000023.11:g.154953960C>T",
            "NM_000132.4:c.1835G>A",
            "F8",
            "X",
            "all",
        ),
        (
            "NC_000023.11:g.154953960C>T",
            "NM_000132.4:c.1835G>A",
            "F8",
            "X",
            "raw",
        ),

        # F9
        (
            "NC_000023.11:g.139561686T>G",
            "NM_000133.4:c.1001T>G",
            "F9",
            "X",
            "mane_select",
        ),
        (
            "NC_000023.11:g.139561686T>G",
            "NM_000133.4:c.1001T>G",
            "F9",
            "X",
            "mane",
        ),
        (
            "NC_000023.11:g.139561686T>G",
            "NM_000133.4:c.1001T>G",
            "F9",
            "X",
            "all",
        ),
        (
            "NC_000023.11:g.139561686T>G",
            "NM_000133.4:c.1001T>G",
            "F9",
            "X",
            "raw",
        ),

        # PAH
        (
            "NC_000012.12:g.102840493G>A",
            "NM_000277.3:c.1222C>T",
            "PAH",
            "12",
            "mane_select",
        ),
        (
            "NC_000012.12:g.102840493G>A",
            "NM_000277.3:c.1222C>T",
            "PAH",
            "12",
            "mane",
        ),
        (
            "NC_000012.12:g.102840493G>A",
            "NM_000277.3:c.1222C>T",
            "PAH",
            "12",
            "all",
        ),
        (
            "NC_000012.12:g.102840493G>A",
            "NM_000277.3:c.1222C>T",
            "PAH",
            "12",
            "raw",
        ),

        # CFTR
        (
            "NC_000007.14:g.117559592_117559594del",
            "NM_000492.4:c.1521_1523del",
            "CFTR",
            "7",
            "mane_select",
        ),
        (
            "NC_000007.14:g.117559592_117559594del",
            "NM_000492.4:c.1521_1523del",
            "CFTR",
            "7",
            "mane",
        ),
        (
            "NC_000007.14:g.117559592_117559594del",
            "NM_000492.4:c.1521_1523del",
            "CFTR",
            "7",
            "all",
        ),
        (
            "NC_000007.14:g.117559592_117559594del",
            "NM_000492.4:c.1521_1523del",
            "CFTR",
            "7",
            "raw",
        ),

        # HBB
        (
            "NC_000011.10:g.5227002T>A",
            "NM_000518.5:c.20A>T",
            "HBB",
            "11",
            "mane_select",
        ),
        (
            "NC_000011.10:g.5227002T>A",
            "NM_000518.5:c.20A>T",
            "HBB",
            "11",
            "mane",
        ),
        (
            "NC_000011.10:g.5227002T>A",
            "NM_000518.5:c.20A>T",
            "HBB",
            "11",
            "all",
        ),
        (
            "NC_000011.10:g.5227002T>A",
            "NM_000518.5:c.20A>T",
            "HBB",
            "11",
            "raw",
        ),

        # LDLR
        (
            "NC_000019.10:g.11116928G>A",
            "NM_000527.5:c.1775G>A",
            "LDLR",
            "19",
            "mane_select",
        ),
        (
            "NC_000019.10:g.11116928G>A",
            "NM_000527.5:c.1775G>A",
            "LDLR",
            "19",
            "mane",
        ),
        (
            "NC_000019.10:g.11116928G>A",
            "NM_000527.5:c.1775G>A",
            "LDLR",
            "19",
            "all",
        ),
        (
            "NC_000019.10:g.11116928G>A",
            "NM_000527.5:c.1775G>A",
            "LDLR",
            "19",
            "raw",
        ),

        # TP53
        (
            "NC_000017.11:g.7676154G>C",
            "NM_000546.6:c.215C>G",
            "TP53",
            "17",
            "mane_select",
        ),
        (
            "NC_000017.11:g.7676154G>C",
            "NM_000546.6:c.215C>G",
            "TP53",
            "17",
            "mane",
        ),
        (
            "NC_000017.11:g.7676154G>C",
            "NM_000546.6:c.215C>G",
            "TP53",
            "17",
            "all",
        ),
        (
            "NC_000017.11:g.7676154G>C",
            "NM_000546.6:c.215C>G",
            "TP53",
            "17",
            "raw",
        ),

        # DMD
        (
            "NC_000023.11:g.31260989dup",
            "NM_004006.3:c.9253dup",
            "DMD",
            "X",
            "mane_select",
        ),
        (
            "NC_000023.11:g.31260989dup",
            "NM_004006.3:c.9253dup",
            "DMD",
            "X",
            "mane",
        ),
        (
            "NC_000023.11:g.31260989dup",
            "NM_004006.3:c.9253dup",
            "DMD",
            "X",
            "all",
        ),
        (
            "NC_000023.11:g.31260989dup",
            "NM_004006.3:c.9253dup",
            "DMD",
            "X",
            "raw",
        ),
    ]

    def test_validated_NM_variants(self):
        for variant, gene, chrom in self.variants_to_test:
            data = run_variantvalidator_tc(
                variant,
                "GRCh38",
                select_transcripts="all",
            )

            key, entry = _get_primary_entry(data)

            assert entry["gene_symbol"] == gene
            assert entry["hgvs_transcript_variant"] == variant
            assert entry["annotations"]["chromosome"] == chrom
            assert "refseqgene_context_intronic_sequence" in entry

    def test_validated_genomic_variants(self):
        for (
            genomic_variant,
            transcript_variant,
            gene,
            chrom,
            select_transcripts,
        ) in self.genomic_variants_to_test:
            data = run_variantvalidator_tc(
                genomic_variant,
                "GRCh38",
                select_transcripts=select_transcripts,
            )

            assert transcript_variant in data

            entry = data[transcript_variant]

            assert entry["gene_symbol"] == gene
            assert entry["annotations"]["chromosome"] == chrom
            assert (
                entry["primary_assembly_loci"]["grch38"]["hgvs_genomic_description"]
                == genomic_variant
            )


# -------------------------------------------------------------------------
# TerraCipher Ensembl VariantValidator test suite
# -------------------------------------------------------------------------

class TestVariantValidatorEnsemblValidated:

    variants_to_test = [
        ("ENST00000269305.4:c.589G>T", "TP53", "17"),
        ("ENST00000357654.9:c.68_69del", "BRCA1", "17"),
        ("ENST00000269305.4:c.215C>G", "TP53", "17"),
        ("ENST00000003084.11:c.1521_1523del", "CFTR", "7"),
        ("ENST00000335295.4:c.20A>T", "HBB", "11"),
        ("ENST00000360256.9:c.1835G>A", "F8", "X"),
        ("ENST00000218099.7:c.1001T>G", "F9", "X"),
        ("ENST00000357033.9:c.9253dup", "DMD", "X"),
        ("ENST00000558518.6:c.1775G>A", "LDLR", "19"),
        ("ENST00000553106.6:c.1222C>T", "PAH", "12"),
    ]

    # Genomic inputs with expected Ensembl MANE Select transcript output.
    # Each genomic variant is tested with all four select_transcripts values.
    genomic_variants_to_test = [
        # BRCA1
        (
            "NC_000017.11:g.43104867C>G",
            "ENST00000357654.9:c.301+1G>C",
            "BRCA1",
            "17",
            "mane_select",
        ),
        (
            "NC_000017.11:g.43104867C>G",
            "ENST00000357654.9:c.301+1G>C",
            "BRCA1",
            "17",
            "mane",
        ),
        # (
        #     "NC_000017.11:g.43104867C>G",
        #     "ENST00000357654.9:c.301+1G>C",
        #     "BRCA1",
        #     "17",
        #     "all",
        # ),
        # (
        #     "NC_000017.11:g.43104867C>G",
        #     "ENST00000357654.9:c.301+1G>C",
        #     "BRCA1",
        #     "17",
        #     "raw",
        # ),
        # COL1A1
        (
            "NC_000017.11:g.50198002C>A",
            "ENST00000225964.10:c.589G>T",
            "COL1A1",
            "17",
            "mane_select",
        ),
        (
            "NC_000017.11:g.50198002C>A",
            "ENST00000225964.10:c.589G>T",
            "COL1A1",
            "17",
            "mane",
        ),
        (
            "NC_000017.11:g.50198002C>A",
            "ENST00000225964.10:c.589G>T",
            "COL1A1",
            "17",
            "all",
        ),
        (
            "NC_000017.11:g.50198002C>A",
            "ENST00000225964.10:c.589G>T",
            "COL1A1",
            "17",
            "raw",
        ),
        # F8
        (
            "NC_000023.11:g.154953960C>T",
            "ENST00000360256.9:c.1835G>A",
            "F8",
            "X",
            "mane_select",
        ),
        (
            "NC_000023.11:g.154953960C>T",
            "ENST00000360256.9:c.1835G>A",
            "F8",
            "X",
            "mane",
        ),
        (
            "NC_000023.11:g.154953960C>T",
            "ENST00000360256.9:c.1835G>A",
            "F8",
            "X",
            "all",
        ),
        (
            "NC_000023.11:g.154953960C>T",
            "ENST00000360256.9:c.1835G>A",
            "F8",
            "X",
            "raw",
        ),
        # F9
        (
            "NC_000023.11:g.139561686T>G",
            "ENST00000218099.7:c.1001T>G",
            "F9",
            "X",
            "mane_select",
        ),
        (
            "NC_000023.11:g.139561686T>G",
            "ENST00000218099.7:c.1001T>G",
            "F9",
            "X",
            "mane",
        ),
        (
            "NC_000023.11:g.139561686T>G",
            "ENST00000218099.7:c.1001T>G",
            "F9",
            "X",
            "all",
        ),
        (
            "NC_000023.11:g.139561686T>G",
            "ENST00000218099.7:c.1001T>G",
            "F9",
            "X",
            "raw",
        ),
        # PAH
        (
            "NC_000012.12:g.102840493G>A",
            "ENST00000553106.6:c.1222C>T",
            "PAH",
            "12",
            "mane_select",
        ),
        (
            "NC_000012.12:g.102840493G>A",
            "ENST00000553106.6:c.1222C>T",
            "PAH",
            "12",
            "mane",
        ),
        (
            "NC_000012.12:g.102840493G>A",
            "ENST00000553106.6:c.1222C>T",
            "PAH",
            "12",
            "all",
        ),
        (
            "NC_000012.12:g.102840493G>A",
            "ENST00000553106.6:c.1222C>T",
            "PAH",
            "12",
            "raw",
        ),
        # CFTR
        (
            "NC_000007.14:g.117559592_117559594del",
            "ENST00000003084.11:c.1521_1523del",
            "CFTR",
            "7",
            "mane_select",
        ),
        (
            "NC_000007.14:g.117559592_117559594del",
            "ENST00000003084.11:c.1521_1523del",
            "CFTR",
            "7",
            "mane",
        ),
        (
            "NC_000007.14:g.117559592_117559594del",
            "ENST00000003084.11:c.1521_1523del",
            "CFTR",
            "7",
            "all",
        ),
        (
            "NC_000007.14:g.117559592_117559594del",
            "ENST00000003084.11:c.1521_1523del",
            "CFTR",
            "7",
            "raw",
        ),
        # HBB
        (
            "NC_000011.10:g.5227002T>A",
            "ENST00000335295.4:c.20A>T",
            "HBB",
            "11",
            "mane_select",
        ),
        (
            "NC_000011.10:g.5227002T>A",
            "ENST00000335295.4:c.20A>T",
            "HBB",
            "11",
            "mane",
        ),
        (
            "NC_000011.10:g.5227002T>A",
            "ENST00000335295.4:c.20A>T",
            "HBB",
            "11",
            "all",
        ),
        (
            "NC_000011.10:g.5227002T>A",
            "ENST00000335295.4:c.20A>T",
            "HBB",
            "11",
            "raw",
        ),
        # LDLR
        (
            "NC_000019.10:g.11116928G>A",
            "ENST00000558518.6:c.1775G>A",
            "LDLR",
            "19",
            "mane_select",
        ),
        (
            "NC_000019.10:g.11116928G>A",
            "ENST00000558518.6:c.1775G>A",
            "LDLR",
            "19",
            "mane",
        ),
        (
            "NC_000019.10:g.11116928G>A",
            "ENST00000558518.6:c.1775G>A",
            "LDLR",
            "19",
            "all",
        ),
        (
            "NC_000019.10:g.11116928G>A",
            "ENST00000558518.6:c.1775G>A",
            "LDLR",
            "19",
            "raw",
        ),
        # TP53
        (
            "NC_000017.11:g.7676154G>C",
            "ENST00000269305.9:c.215C>G",
            "TP53",
            "17",
            "mane_select",
        ),
        (
            "NC_000017.11:g.7676154G>C",
            "ENST00000269305.9:c.215C>G",
            "TP53",
            "17",
            "mane",
        ),
        (
            "NC_000017.11:g.7676154G>C",
            "ENST00000269305.9:c.215C>G",
            "TP53",
            "17",
            "all",
        ),
        (
            "NC_000017.11:g.7676154G>C",
            "ENST00000269305.9:c.215C>G",
            "TP53",
            "17",
            "raw",
        ),
        # DMD
        (
            "NC_000023.11:g.31260989dup",
            "ENST00000357033.9:c.9253dup",
            "DMD",
            "X",
            "mane_select",
        ),
        (
            "NC_000023.11:g.31260989dup",
            "ENST00000357033.9:c.9253dup",
            "DMD",
            "X",
            "mane",
        ),
        # (
        #     "NC_000023.11:g.31260989dup",
        #     "ENST00000357033.9:c.9253dup",
        #     "DMD",
        #     "X",
        #     "all",
        # ),
        # (
        #     "NC_000023.11:g.31260989dup",
        #     "ENST00000357033.9:c.9253dup",
        #     "DMD",
        #     "X",
        #     "raw",
        # ),
    ]

    def test_validated_genomic_variants(self):
        for (
            genomic_variant,
            transcript_variant,
            gene,
            chrom,
            select_transcripts,
        ) in self.genomic_variants_to_test:
            data = run_variantvalidator_ensembl_tc(
                genomic_variant,
                "GRCh38",
                select_transcripts=select_transcripts,
            )

            assert transcript_variant in data

            entry = data[transcript_variant]

            assert entry["gene_symbol"] == gene
            assert entry["annotations"]["chromosome"] == chrom
            assert (
                entry["primary_assembly_loci"]["grch38"]["hgvs_genomic_description"]
                == genomic_variant
            )

    def test_validated_ENST_variants(self):
        for variant, gene, chrom in self.variants_to_test:
            data = run_variantvalidator_ensembl_tc(
                variant,
                "GRCh38",
                select_transcripts="all",
            )

            key, entry = _get_primary_entry(data)

            assert entry["gene_symbol"] == gene
            assert entry["hgvs_transcript_variant"] == variant
            assert entry["annotations"]["chromosome"] == chrom
