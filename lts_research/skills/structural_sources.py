"""Small, public, pinned method atlas; search is local and has no proof authority."""
import re

from lts_research.config import check
from lts_research.skills.theorem_cards import card

GLN = "constantterm/gln"
GLN_REV = "9924a353b78b2920c20fdf585ae0e302d6206451"
WST = "theblobinc/Witness-State-Theory"
DUO_REV = "639438f00aec93011e5311eb02a4694d68aa2d17"
DUO = "labs/wst-duo-projection-lab/"
RIEMANN = "waltonfuture/Riemann-8K"
RIEMANN_REV = "bfcf9a353d70a5b3301780161053ec2871b336e9"
ATG = "lts-arithmetic-tensor"
WITNESS = "lts-witness-preservation"
RANK = "lts-symbolic-rank-certificates"
WORD = re.compile(r"[a-z0-9]+")
STOP = {"a", "an", "the", "for", "of", "and", "in", "on", "to", "proof", "method", "theorem", "theorems"}
LIMIT = 4


def entry(id, tags, skills, words, source):
    return dict(id=id, tags=tags.split(), skills=skills, keywords=words, card=source)


def catalogue():
    """Independent summaries, not theorem import or verification."""
    return [
        entry("gln-exact-gluing", "exact-gluing shared-boundary exact-intersection seam-correction",
              [ATG, WITNESS], "gln partition contraction paired legs boundary seam intersection",
              card(GLN, GLN_REV,
                   "GaussianModel/AbcAndZeta/NonTreeFunctional/VertexModels/Gluing.lean",
                   blob="afd7509589e44ad1cb339f7e7945544cce854b34",
                   status="external-formal-claim", declaration="partitionFunction_glued",
                   hypotheses="Actual paired legs, disc pieces, compatible forms and maps, finite shared label set.",
                   conclusion="Partition function of the glued object is a finite weighted sum over the shared labels.",
                   mechanism="Contract exactly on the shared boundary; retain actual weights and multiplicities.",
                   applicability="Faber compatible pinned local matchings; Collatz exact endpoint and valuation-word concatenation.",
                   failureCases="Matching cardinalities or local nonemptiness do not establish compatible labels or legal return.",
                   transferObligations="Construct the actual interface and return map; check source binders and local toolchain independently.")),
        entry("gln-spectral-filtration", "spectral-filtration",
              [ATG], "gln filtration spectral measure prime power profile",
              card(GLN, GLN_REV,
                   "GaussianModel/AbcAndZeta/ModuloPrime/SpectralMeasure/Laws.lean",
                   blob="35ac43872d133680ea1ea648c95c20cb278abdc0",
                   status="external-formal-claim", declaration="filtration_mono",
                   hypotheses="Actual spectral representation and profile; read the precise order and operation.",
                   conclusion="Monotonicity of the filtration; related filtration_leAlong_pow_mul concerns prime powers.",
                   mechanism="Track the filtration on its actual spectral representation.",
                   failureCases="An arbitrary prime, rank proxy or spectral fit need not obey the same law.",
                   transferObligations="Prove representation, actual profile, field and scope; monotonicity alone is not strict descent.")),
        entry("gln-normalized-estimate", "normalized-failure",
              ["lts-structural-obstruction", ATG], "gln normalization maximum coefficient tame irreducible three circles",
              card(GLN, GLN_REV, "PCurvature/CircleEstimates/Main.lean",
                   blob="25e8d9fe270543bb1efc309635d86d44daf66ede",
                   status="external-formal-claim", declaration="Sys.Tame.three_circles",
                   hypotheses="Tame irreducible system, polynomial degree at most N and initial coefficient smallness.",
                   conclusion="Uniform estimate; its proof normalizes the maximum coefficient to one.",
                   mechanism="Normalize the true object under a justified nonzero scaling before proving an estimate.",
                   failureCases="Normalization at zero, or scaling that changes legal witnesses or the required estimate.",
                   transferObligations="Verify the source hypotheses and that scaling and return preserve the actual failure; no arbitrary target estimate follows.")),
        entry("gln-determinant-descent", "witness-descent rank-minor",
              [WITNESS, RANK], "gln witness descent determinant nonzero minor column linear formal power series",
              card(GLN, GLN_REV, "PCurvature/Basic/LinearDescent.lean",
                   blob="ee54c7ded710bb0e0fcdff0574fdb65b4e9cab16",
                   status="external-formal-claim", declaration="exists_down_det",
                   hypotheses="Nonzero determinant of an actual matrix over L⟦X⟧ with base field K and extension L; maps are chosen in the conclusion.",
                   conclusion="There exist columnwise linear descents with nonzero descended determinant.",
                   mechanism="Preserve a specific determinant witness under an explicitly constructed descent.",
                   failureCases="No common global map, arbitrary simultaneous certificate or legal discrete witness follows from columnwise nonvanishing.",
                   transferObligations="Check the base-field and power-series premises, actual minor and all needed simultaneous constraints and return maps.")),
        entry("gln-minimal-degree-certificate", "minimal-polynomial-degree",
              [RANK], "gln minimum minimal polynomial degree homogeneous nonzero certificate spectral matrix",
              card(GLN, GLN_REV, "ForMathlib/LinearAlgebra/Spectrum/MinimalDegree.lean",
                   blob="c979ae020a5683c79318d05223f788eae4b87af7",
                   status="external-formal-claim", declaration="exists_isHomogeneous_forall_minpolyDegree_le",
                   hypotheses="Actual finite square matrix A of size n over a field.",
                   conclusion="A homogeneous polynomial of degree at most n² is nonzero at A; nonzero at B preserves a lower bound on its minimal-polynomial degree.",
                   mechanism="Encode a specific matrix invariant using a nonzero polynomial certificate.",
                   failureCases="A minimal-polynomial degree lower bound is not a matrix-rank lower bound; the certificate need not be a minor.",
                   transferObligations="Establish the actual parameterization and specialization, and prove any claimed implication to the target invariant separately.")),
        entry("gln-residual-charge", "seam-correction residual-complexity defect-budget",
              [ATG, "lts-certificate-design"],
              "gln cluster mass cut darts surface embedding genus defect correction budget",
              card(GLN, GLN_REV, "ForMathlib/Combinatorics/SurfaceMap/Division.lean",
                   blob="b71d0ea9fe20afe08491a1ea15aee225bef427d6",
                   status="external-formal-claim", declaration="clusterMass_le",
                   hypotheses="Degree at most four, unique darts, actual surface-map embedding, genus and stated cost.",
                   conclusion="Cluster-mass bound; related card_cut_le controls the corresponding cut size.",
                   mechanism="Partition a real object, then account for all residual seams in a decreasing complexity and cost budget.",
                   applicability="Correct partial matchings or trajectory interface defects if a legal local repair exists.",
                   failureCases="No cost bound for arbitrary graphs or generic complexity classes follows.",
                   transferObligations="Show each repair is legal, strictly decreases a well-founded measure, and charge total correction independently.")),
        entry("duo-joint-observation", "joint-observation distinguishing-witness joint-rank",
              [WITNESS, ATG, RANK], "duo projection observation joint fibers separating minimal witness stack rank",
              card(WST, DUO_REV, DUO + "README.md",
                   blob="9b44e86e2e23099a2c2af2edd18459e6d6df76b4",
                   status="external-computational",
                   hypotheses="Actual observations on one admissible state space, with their joint map specified.",
                   conclusion="Adding observations refines fibers; linear-stack rank concerns a genuine finite-dimensional linear map.",
                   mechanism="Separate the first consumer-relevant collision with the smallest sufficient observation.",
                   applicability="Faber jointly check original pins; Collatz distinguish states that have differing next-step guards or outputs.",
                   failureCases="Dimension n-rank applies to a linear kernel, not arbitrary affine/nonlinear state reconstruction.",
                   transferObligations="Prove the joint fibers preserve the named property, establish rank and legal domain when using linear algebra.")),
        entry("duo-temporal-observation", "temporal-observability distinguishing-witness",
              [WITNESS, "lts-symmetry-analysis"], "duo temporal future transition observation sampled automorphism invariants",
              card(WST, DUO_REV, DUO + "STATE.md",
                   blob="8504e3e15dc165cdc0c68cc9d79cf790e50e685b",
                   status="external-computational",
                   hypotheses="Actual allowed transformations, composition, observation functions and domain guards.",
                   conclusion="Reported experiments examine joint observations and matching sampled automorphism invariants.",
                   mechanism="Use observations of legally reachable futures to test finer equivalence.",
                   applicability="Audit an exact Collatz residue/valuation transition, or a Faber orbit summary and pin transport.",
                   failureCases="Sampled invariant agreement is not equality of generated algebras or global future equivalence.",
                   transferObligations="Prove transition closure or the required one-way witness lift; specify the horizon and what remains open.")),
        # Empty gap list: this is only a manual discovery/evaluation pointer.
        entry("riemann-8k", "", [], "riemann 8k dataset demonstrations exercises intermediate theorem benchmark holdout",
              card(RIEMANN, RIEMANN_REV, "README.md",
                   blob="27e28d98edcab74117f653b592bcd7d139a564da", status="manuscript",
                   conclusion="Reference describing 8058 demonstrations, 4782 exercises and 4139 intermediate theorems; paper arXiv:2612.32252.",
                   mechanism="Manual discovery and prospective evaluation design only.",
                   failureCases="A demonstration or theorem label does not establish a verified proof or observed performance gain.",
                   transferObligations="Verify complete proof and axioms; hold out entire theorem families. No training, dataset retrieval or automatic evaluation.")),
    ]


def search(gaps=(), *, query=None):
    check(query is None or isinstance(query, str) and 0 < len(query) <= 300 and query.strip(),
          "Structural query must be bounded text.")
    tags = set(gaps)
    words = set(WORD.findall(query.casefold())) - STOP if query else set()
    matches = []
    for row in catalogue():
        fit = tags.intersection(row["tags"])
        matched = words.intersection(WORD.findall(row["keywords"]))
        if (query is None and not fit) or (query is not None and not matched):
            continue
        matches.append((len(fit), len(matched), row["id"],
                        {key: value for key, value in row.items() if key != "keywords"} | {"fit": sorted(fit)}))
    matches.sort(key=lambda r: (-r[0], -r[1], r[2]))
    return dict(entries=[r[3] for r in matches[:LIMIT]],
                sourceKind="selective-pinned-public-atlas",
                networkUsed=False, applied=False, reviewRequired=True)


def optional(gaps=(), *, query=None):
    """No new required path; optional catalogue failures must not stop research."""
    from lts_research.config import ConfigError
    if not gaps and query is None:
        return {}
    try:
        result = search(gaps, query=query)
    except (ConfigError, OSError, ValueError, TypeError, KeyError):
        if query is not None:
            raise
        result = dict(status="unavailable", entries=[], networkUsed=False, applied=False, reviewRequired=True)
    return {"structuralDiscovery": result} if query is not None or result["entries"] or result.get("status") else {}
