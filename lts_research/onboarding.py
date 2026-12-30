"""Private installation and versioned, non-secret project preferences."""
from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile

from . import native, project, shared
from .catalogue import SQLite, build
from .skill_files import installed as skills
from .config import check, fields, parse
from .ledger import canonical, digest
from .store import Store
from .private_path import outside_git

POLICY = ".lts/policy.json"
DEFAULT = dict(version=1, reserve=30, seconds=3600, tokens=None, publicSubmission=False)
# Projects made with the low-level editor have no spending or publication preferences.
LEGACY = dict(DEFAULT, publicSubmission=False)
BEFORE_MCP_ACTIONS = {
    ".agents/skills/lts-install/SKILL.md": "dc380c946a01505572d3db97067765d3b317a64131c310b92dff580f502aaa4c",
    ".agents/skills/lts-research/SKILL.md": "d5af50444503897c589e4f3888e10170d9246f98d421c6572e4cd540e1fbc8c9",
}
BEFORE_OFFICIAL_READS = {
    ".agents/skills/lts-submit/SKILL.md": "aef18418258ce438ea666226eb14f9d642a1bdd401efe2411f028444a82a15ac",
    ".agents/skills/lts-install/SKILL.md": "7b325f1a89b582e7dccef94b1688d535182fbb9c4978a614bc3136af1b19b6a4",
    ".agents/skills/lts-research/SKILL.md": "dcb71e86b03d1b986952bd0c6936654565a4b9cd0679ce9984846fe0a1575430",
}
BEFORE_KIMIHIRO_METHODS = {
    ".agents/skills/lts-arithmetic-tensor/SKILL.md": "b2d3e9a36fdae0ce0028da6462f887fe822c93af849a26c05efde4369f1815e4",
    ".agents/skills/lts-arithmetic-tensor/references/index.md": "9a2370dd0f2c0abde722235e055323725503f4c0a7c18ca6ecae0f929f6901ef",
    ".agents/skills/lts-mathematical-research/SKILL.md": "332c22c3f2ff29e9a3ae1fc55277fa5a23341aac3ed711fcda936182ba4a1796",
    ".agents/skills/lts-skill-selection/SKILL.md": "7921db72289397a2205d18eaf417a2d8632b9aba4afb9528686da15e1ea89b7b",
    ".agents/skills/lts-skill-selection/references/strategist.md": "aafcea751c788b8992b00006fe937fd0c1a6e27c7adf9a37f668e40675c1194b",
}
BEFORE_OPEN_FOCUS = {
    ".agents/skills/lts-mathematical-research/references/root-composition.md": "b8593aa09f41964a4f6cd71d72c7257f0ac13d91186c42a8ffacf8920f21a1d7",
    ".agents/skills/lts-research/SKILL.md": "1c651aa1748317c979677ebf6d5cf0689fa96c0f7fe4b3ec34b68d6d2fed17d9",
    ".agents/skills/lts-install/references/dot.md": "a79dee24cc5c2d6de0297ef6d71eb1681fdc39674725687d2bb70c645fae8ae3",
    ".agents/skills/lts-mathematical-research/SKILL.md": "14ba33326ec3f328f88b9fa21ef0bef22c2f12234ce44fd75e9781764e65cab4",
}
# Exact stock guides shipped before the compact certificate workflow.
BEFORE_COMPACT_CERTIFICATES = {
    ".agents/skills/lts-lean-formalization/SKILL.md": "7463311f2faa508ac94dc1875131701e17af98eee8cdb5be08a6ecbfba95e05b",
    ".agents/skills/lts-structural-obstruction/SKILL.md": "09f459adee0d34a3723e326e403a5b2d675f0e883a97e0b59788dc96374a75c7",
    ".agents/skills/lts-certificate-design/SKILL.md": "5a4c47c0baa8689c4b1c51ba87eaa4d7d9844e47028226e16d6d4c521473efc3",
    ".agents/skills/lts-mathematical-research/SKILL.md": "6b91bd0264b24bc24a9c7d9c1cd3516cb9500154fdec4002ea1a4302a843cc58",
}
# Exact stock guides shipped before root-first compositional research.
BEFORE_MAP_GUIDE = {
    ".agents/skills/lts-mathematical-research/references/root-composition.md":
        "06eb5bebce16f756ec904298d604d3987406f2228ba22e20782908581d8a6213",
}
BEFORE_ROOT_COMPOSITION = {
    ".agents/skills/lts-mathematical-research/SKILL.md": "8a8727517f36e68ddecdb3d50344db123369bdbc718a26d0651f68c860724a1e",
    ".agents/skills/lts-research/SKILL.md": "601ca13772315eb69a7ed055ceec90ce047f1292b08c8b066838537484d8e024",
    ".agents/skills/lts-install/references/dot.md": "1274d80c9ff4205711d2a72d452022dc6f702cbc75e94bbc0337739a86a9a50c",
    ".agents/skills/lts-delegation/SKILL.md": "e28785c049dbc0f07f9197d0bbba8cb9097c5d02489b89725106f8d9edbc41b6",
    ".agents/skills/lts-skill-selection/SKILL.md": "c93ec8aa19c7d5f09a70a603d9048040f90aba0fbd50d1a23d786a593c4eaad9",
    ".agents/skills/lts-skill-selection/references/strategist.md": "0b4370a7018901b79d2c32b4b811eaa6bd2e30a843e025a2f20b9654aecc64d3",
    ".agents/skills/lts-lean-review/references/coverage.md": "c668779ecce800dea7f9904d01b08f528c37fef9e1268b011151d681d2687b85",
}
BEFORE_HOST_ROUTING = {
    ".agents/skills/lts-research/SKILL.md": "788d5e31de57ef44deff235d80fa5a7d3d5c72a2533e2f53b8d33e35d3fd1789",
}
BEFORE_HOST_GUIDES = {
    "AGENTS.md": "6743d045bf423cb9e3dcd690b51f6ececb80ecbcd473574d1b2f3a76d6ae797c",
    ".agents/skills/lts-install/SKILL.md": "348b7cb0043570f8fa48ca37b23df9fbe87d7f006acf256a3d5041d64fe9ea29",
    ".agents/skills/lts-research/SKILL.md": "a724dc485d44c3b644d00b3093ed7e6392bc354ab951f81f7af60e4e8d083121",
}
BEFORE_MATH_SOURCES = {
    ".agents/skills/lts-skill-selection/SKILL.md": "5e8a5553cb3b2cfaa98f76e83d916e34b5d4a92f0ef7781d066c050433b9d4aa",
    ".agents/skills/lts-skill-selection/references/strategist.md": "4451d18b5fe6159cde1177b800f950a62217af05d342428cb45f34deba4442ee",
}
BEFORE_DEFAULT_MIX = {
    ".agents/skills/lts-research/SKILL.md": "f20eeddf69a31b7cb9e6ee02fc3842a0b25980f70ba82ac4b35feefc38893f36",
}
BEFORE_DESK_FIRST = {
    ".agents/skills/lts-research/SKILL.md": "5ebe2ebada83724cea97970a3f969dfb838df4224a34a9397d2daf554d129bd8",
    ".agents/skills/lts-delegation/SKILL.md": "6355a30921f8357a934eb6284568cc60a6c78a5643fd31752110775bc610443b",
    ".agents/skills/lts-install/SKILL.md": "97f221857f9b82ffa8a5c5c1a0eb5fc7851fa0f16e3a6481d915d151f8f58f66",
}
# Exact unedited stock submission skill shipped before delivery streamline #132.
BEFORE_DELIVERY_STREAMLINE = {
    ".agents/skills/lts-submit/SKILL.md": "3e2feaa3e2372548a831d67baf6a42a566608da388c8a8913f0bb458bf26a6be",
}
BEFORE_LOCAL_LEAN = {'AGENTS.md': '0f3bedc408cbb659f57b4390e7af6d3b27ac5904d8ea095ca64ff75e2db983c2', '.agents/skills/lts-research/SKILL.md': '9f2f78982af86b18909f19ac93821ea804ece64b97c5f74d2e0baa70befc88e0', '.agents/skills/lts-submit/SKILL.md': '4059618d861c45522c8ca20bc0c2015e680299bc9ff5f0aaf7e978979cc36445', '.agents/skills/lts-pattern-to-proof/SKILL.md': '20f4fe407809d0b35cea980f1a50109b18ea65fa0353f4ddb20825ada6ec66d2', '.agents/skills/lts-lean-formalization/SKILL.md': '264fb7a0f375d42ffe444d11ec79d71691284f53c8b387066d854de40edf5d35', '.agents/skills/lts-lean-draft/SKILL.md': 'fa9ef1606761d566507228001d1d70c85fccc42a6349ba8ca6350d32be79d90b', '.agents/skills/lts-lemma-transfer/SKILL.md': '59aec91197753d1291d0b788b4632cf65f9eb350c389c650dae71a5b6c97241b', '.agents/skills/lts-install/SKILL.md': 'c1677ee03b51692b4096fdd42fdadaaf35d04c035ee4ceb6dcdf42464e41ee9f'}
BEFORE_LTS_CONTRACT_CLEANUP = {
    ".agents/skills/lts-lean-formalization/SKILL.md": "4056f8ae258631adf522388cffce6ed714592f503646e323c206a1196223b6bc",
    ".agents/skills/lts-proof-architecture/SKILL.md": "ba4207e06a52bdbec14a3664d9fcb4614e4fd2f38ff3125579d811e88ebcd698",
    ".agents/skills/lts-mathematical-research/SKILL.md": "4e208d608e926da3f584fe63d4d04f37cb8adf3e6b92e7ac5c82d2098af0c5af",
    ".agents/skills/lts-arithmetic-tensor/SKILL.md": "ab0d92affd0dcb03d50b8493f70ff29057da7eb32ed93b833f48bebb89be1b93",
}
BEFORE_SKILL_REFRESH = {
    ".agents/skills/lts-arithmetic-tensor/SKILL.md": "d45fa9bf578e3cff5869dcd0299fc9a5c3a46e6aef0ba3acc351f4be17d6da03",
    ".agents/skills/lts-certificate-design/SKILL.md": "1360e7e43830428f139e72bbc9e9d1cc27b9da77d2d0a9eaabf3f1aeb088ad11",
    ".agents/skills/lts-earlier-together-inside/SKILL.md": "637adf78fa4b9f14a5cc92a3717afd31dc12df3bf507592ec2b7c7f04b17f48b",
    ".agents/skills/lts-lean-formalization/SKILL.md": "ca3e57a521de05d2ab57031315b6d95e494a8a858baecabb39ee50fe5dbacfe3",
    ".agents/skills/lts-mathematical-research/SKILL.md": "acac638d085c7468484fdf79b6fe1842cb4b27b33682a276845c2252c4cfbb6e",
    ".agents/skills/lts-research-triage/SKILL.md": "77d93729dafbb52785d60ea181a04ba6cb3a44a2d49fcc3e74d66a6e4f6b509e",
}
# Exact managed guide shipped immediately before the shared Dot round projection.
BEFORE_DOT_ROUND_HISTORY = {
    ".agents/skills/lts-research/SKILL.md": "ab97908b9900d83071bf48e7a12d1db7d1a097583e87c09997e8e10a9ca3cb49",
}
BEFORE_SHADOW_EVIDENCE = {
    ".agents/skills/lts-delegation/SKILL.md": "fb715ed3b3db3d2987549c877acc427992ac9f593b0a317d4a0e5e1e54eb03f2",
    ".agents/skills/lts-research/SKILL.md": "431d4ad08c448df787e3ee7f7ddc775947996a89260a7185f78e4c2164ccb943",
    ".agents/skills/lts-skill-selection/references/workflow.md": "69dad33ce76e8b2d9678efc98bd0f73613e3ba0b7331b925ba23a8156200512e",
}
BEFORE_PROOF_ROUTES = {
    ".agents/skills/lts-skill-selection/references/workflow.md": "4f04b1bc2e2916b4fd93803d5176a49323a7a9b00d078998d9a4cf62f27ac510",
    ".agents/skills/lts-skill-selection/references/strategist.md": "7163912f4a60ef39247d9c91287b3c5becbc9575454dd91efb36c4f51030aa08",
}
BEFORE_MULTIPLICITY = {
    ".agents/skills/lts-skill-selection/SKILL.md": "528f85c3a82b27e4e83d8d0b3573531c71245801e605e1f761431dcf6983a80f",
    ".agents/skills/lts-witness-preservation/SKILL.md": "299217cfb03f8adc7cdfce30100e86fadd0f46f06dfa72bede1bdf4845e2abd4",
    ".agents/skills/lts-research-triage/SKILL.md": "9786fc45e97776d817d79dadd29f76d41e65b4efa55bf633b086a476c65b8681",
}
BEFORE_STRUCTURAL_RECALL = {
    ".agents/skills/lts-skill-selection/SKILL.md": "1fc4639e9b75ee7bb3057d2773751fbd8fabb580f1f636c28c4fcfcc6f50a324",
    ".agents/skills/lts-skill-selection/references/workflow.md": "c66f635ac1bbf779044505df50792b4749d5463f5522f06f498190c5102f16a0",
    ".agents/skills/lts-witness-preservation/references/contract.md": "4767f87b6be38854f288753bd114f62d6dfcf8b700c4657e8ce0bb2f0f31f19c",
}
BEFORE_METHOD_STRATEGY = {
    ".agents/skills/lts-research/SKILL.md": "a6b410ba49ddde2e49101b3d547d1fdf24bbcc9a30fc455a8e70815cf1faa8ed",
}

BEFORE_STRUCTURAL_METHODS = {
    ".agents/skills/lts-countercheck/SKILL.md": "1c7fefa840bf3a8b7eb3d2dd7271797d99e97c25d026c5c19cafd25aa45baeaa",
    ".agents/skills/lts-lean-review/SKILL.md": "5b8d662b8cdf5c1cf28d8d47265e54d833a95ed4066aeaef88d48aa6eb6e77b9",
    ".agents/skills/lts-mathematical-research/SKILL.md": "7ce82fc11a60562fd8d134c7fc0ec407887204b557cf4ec36582b5e44f430988",
    ".agents/skills/lts-proof-progress/SKILL.md": "29883e0a74ff7ba3c8b0e4edeb76fbfdf0800c2e3a1840ec322ef2a86a43ee9e",
    ".agents/skills/lts-research/SKILL.md": "a4b84d80b8a0726a4f5d322367707a2e3de349281e0bec88665d6e4126db5681",
}
BEFORE_TEMPLATE_COVERAGE = {
    ".agents/skills/lts-mathematical-research/SKILL.md": "164355c3717aec6dcd7962db69b7660b6f9b454911c1403845d6750d2a18a3e9",
    ".agents/skills/lts-research/SKILL.md": "c35bed8beb52928db56a7c8350748556c4938096bf37ba00846191631fd945d9",
    ".agents/skills/lts-research-triage/SKILL.md": "260de095225fe2e5a3c1b4df605ff1d6b64927e69f13e76faf1bddc6ad6117be",
    ".agents/skills/lts-proof-architecture/SKILL.md": "de1657678073f8386c0a06fc6ac2001dcda15c67bb47086bac0c55a9db36848a",
    ".agents/skills/lts-proof-progress/SKILL.md": "b003ac560a4198ca206457156736f7f7c3073032937ce2296a493387321e5782",
    ".agents/skills/lts-earlier-together-inside/SKILL.md": "b083d84a4961f018f4279cc9917e5bb1aff74e8a3189baa1af1da3fc7b2df7dd",
    ".agents/skills/lts-lean-formalization/SKILL.md": "1365a90936e95afac4a40ca7d334f168883b7e73075944977857fa097ab8385c",
    ".agents/skills/lts-arithmetic-tensor/SKILL.md": "acc42f27dada528da24a43c6407faaaeb543a8ea6fbbf36ca89fa11ccf8ee519",
}
BEFORE_VAULT_CONTINUITY = {
    ".agents/skills/lts-research/SKILL.md": "b922104acc0747cdf7adda42310c62d453801eeba8f84eaa54eb7a5f8df6550f",
    ".agents/skills/lts-submit/SKILL.md": "568bdfd4c82c126dc320741ace19f9555f8c655cd45508142cef7d4b1cb3f155",
}
BEFORE_DESK_EVIDENCE = {
    ".agents/skills/lts-research/SKILL.md": "620c32b61a7a902aa79c8c9b2dac65919f569857716c03c1d203f15605fea098",
    ".agents/skills/lts-submit/SKILL.md": "88f7b22c71c4996f1a067279e33ae21e443a5368bf904a4377792e0500b9f3f9",
}
BEFORE_DESK_CHECKS = {
    ".agents/skills/lts-submit/SKILL.md": "2128e70f4c4989a94e3150a0a58ba3d5e71f24eb28255c402359ef0318dafb31",
    ".agents/skills/lts-research/SKILL.md": "dffab7d59a00dba02f989145048cfba7563065e9b2e46c757eb094f5ce9e6591",
}
BEFORE_ARCHIVE_LOCK = {
    ".agents/skills/lts-research/SKILL.md": "ca3b0b3539afe8c31faee5b4d334c69fa07d413d7a4d47e8bdcb3f1e899ad073",
}
BEFORE_DIRECTED_BRIEFS = {
    ".agents/skills/lts-delegation/SKILL.md": "13f598c18733e7103218883632ada0e1e4899b423e49d16ffcf6810a220f14e5",
    ".codex/agents/lts_reducer.toml": "005d79a57a31d0f3531ecf3ed0dd9037d0132541a61c015f5b3c9c1e07cfe47f",
    ".codex/agents/lts_wiki_scout.toml": "4806a161831952cd09052755f88e0c127b90cda19c5aafff296aad0f61855eb9",
}
BEFORE_SKILL_SELECTION = {
    ".agents/skills/lts-research/SKILL.md": "4bd76ce9604823cc7f90f9b7ef4cd58b5f90ee0d8ac0c38ef24df4a74a59232a",
    ".agents/skills/lts-delegation/SKILL.md": "4924827e49ca70247283fbd74ce428140308cda234b8d922a77b486a7d055051",
}
BEFORE_MCP_CORE = {
    ".agents/skills/lts-research/SKILL.md": "3d0ba9fb131c9f7ac8969b4d12c4e76ee33e29548474a16cdcb4ab615d61311f",
    ".agents/skills/lts-install/SKILL.md": "53851f193b3eb3f304ab8f4da122cefe3a23cf23bf40a55c0bdfaaa8b5ff3fbb",
}
BEFORE_AGENT_MODELS = {
    ".agents/skills/lts-research/SKILL.md": "c0b5947f99cf801083300dd3ee849cdca5dfbd534b6da905e3b7bbc47c155eb3",
    ".agents/skills/lts-delegation/SKILL.md": "1536a4abb34ba2058b38bc30dfb05efc816ace85d488da505da2df93878972e5",
}
BEFORE_DESK_OBSERVER = {
    ".agents/skills/lts-research/SKILL.md": "2c2d56df0d2a08a7316072d6635684bdb72d394a1e281ab3e46474048e32deff",
}
BEFORE_CHAT = {
    "AGENTS.md": "c406618244781338210644d4cb7811bee3f95fff9bfca2319353c45f74fd53eb",
    ".agents/skills/lts-research/SKILL.md": "49a9c49873add61ef27d706e73cc1ed2ccd4b0bd5371cec7cb0aa46feea62954",
    ".agents/skills/lts-delegation/SKILL.md": "04694df057269320e9f4f23a88a7788a9670b87cb0883624ae0e7f6f18f785fa",
    ".agents/skills/lts-submit/SKILL.md": "2e4c16af24e3e3639436bc5507d0bb600127115d1ec38de8a28d74c8b97df740",
    ".agents/skills/lts-install/SKILL.md": "8cf5fc243901082b42be8eca88f8780a3dbd7a62da702eb2adbecdff0696f1dc",
}
BEFORE_SCOPE_REPORT = {
    ".agents/skills/lts-research/references/observation.md": "6ea3551463d9497221f18db85a2fd44093cdf1ce3a807518e429af6b8cc4020d",
}
BEFORE_AGENT_DISCOVERY = {
    "AGENTS.md": "ea5b6625f2715edcf484b917b4e1ae27eaa24378f5174722d9da20361802ebe1",
    ".agents/skills/lts-research/SKILL.md": "5fbcbe04da30270a56f06ae7199a7275fe3e7b5a9ec0c1636439777165e9dd8b",
}
BEFORE_11B = {
    ".agents/skills/lts-research/SKILL.md": "e807201c18200c8d22e133de674b6c395871af7850f313bae5553dec944ce14e",
}
BEFORE_11C = {
    ".agents/skills/lts-research/SKILL.md": "3126acfd9236ef53ec7f84ceda100e720c0ed8c8ace33f6efeabbfa9cdc01866",
}
BEFORE_11F = {
    "AGENTS.md": "570bc2f56dfc3321925372af9615f8ea56ea4ca7ef0460b07051557d9a21eeed",
    ".agents/skills/lts-research/SKILL.md": "75181310b619619772f9bc0adf2ca08709f5927a66fbce913eb177b0920584e3",
    ".agents/skills/lts-submit/SKILL.md": "4029c1a82a8fc059e3e57a4037821ea2fc8144698cbbcb78817b79d1a3e84df6",
}
BEFORE_11G = {
    ".agents/skills/lts-research/SKILL.md": "11c2986fb61b79354f2e137722fde9a38eef75f53b25b39eadb1f0aeaf8ad3ae",
}
BEFORE_11H = {
    ".agents/skills/lts-research/SKILL.md": "2697fe7adb88ec28332e8d9751c5f1098a04b1f8a9196eb6b74e64ce05c8f901",
}
BEFORE_11I = {
    ".agents/skills/lts-research/SKILL.md": "6202971a8321918e20832f566e3f6e9bb3fb2e4b509563aa4c04158ed91c1996",
}
BEFORE_PROBLEM_SCREEN = {
    ".agents/skills/lts-research/SKILL.md": "4010348075b7df2b073dfd501882b4a683a8287ea552c0e8f573d21bf54db1a7",
}
BEFORE_TIMED_RESEARCH = {
    ".agents/skills/lts-research/SKILL.md": "236af43c652f2c3bc2ae86c3a712c956c78e98d6de7d882efd858ab7316d2d84",
    ".agents/skills/lts-submit/SKILL.md": "43c0a6fbda17de19352a98700d82d88fb876d69a80182e759fa8d3a0665336b0",
}
BEFORE_MIXED_DISCOVERY = {
    "AGENTS.md": "f03ea5b474a619559e86a548d31b0ef4e3210ba0fba455794d4ef78ade818f81",
    ".agents/skills/lts-research/SKILL.md": "454bebc41a1fc18469feb18905aab4b17a945b464f2f4218dca161b43cc0fb10",
}
BEFORE_STATEMENTS = {
    "AGENTS.md": "bd4e8b50d7a8d1f6589cdcf00c14f235d9e0bc8826e3e77c7f02a770d9f633e3",
    ".agents/skills/lts-submit/SKILL.md": "646ef1c4b3f495dbb60dbef0c8ba4b1c03124c69ac7ebc439f83e0c779b0fc5c",
    ".agents/skills/lts-research/SKILL.md": "6f4dd6eaa96844839fa657b1d2b613788b2072f5833eb8afcffb1dbb6b66a958",
}
BEFORE_OPTIONAL_CAP = {
    "AGENTS.md": "cf9dc781be6d9504b2380d69716ec05dbc79ce6435d86540549df8709cff522c",
    ".agents/skills/lts-research/SKILL.md": "fe15b054f8bd4b85b9c9c1878403709712ec93d68033e2043e8ea58de41446d2",
    ".agents/skills/lts-install/SKILL.md": "5a6ee53050ce2fd1099307d394426a38e7bbd5bf361add4b9333c21efd5cc727",
    ".agents/skills/lts-submit/SKILL.md": "ec278d53648d016dcf114543d6b367a46c50bbee43bea02900da8dcca4cf8b8b",
}
BEFORE_11A = {
    "AGENTS.md": "d2cf87c270ef42da9425cf244e4dee6a53f9fbeba9d94156309b889c901461a7",
    ".agents/skills/lts-research/SKILL.md": "3269fe9be4b81a8ca8e5fedb6732e58fa9ce8234b54da2d816038e593653aa39",
    ".agents/skills/lts-install/SKILL.md": "4cccd485171cb8edf0995415d859c44b40fac2d43cbdc1b10b1b6efacb0f5470",
}
GUIDED = {
    "AGENTS.md": "65afd570fd01411b455b7f62bf026322768b7340ead5341e64327853227f07bd",
    ".agents/skills/lts-research/SKILL.md": "22bc0de8d616d1bb94b42f1fc833da2dfc494fdf5c730a5631af9b1ada6905d2",
    ".agents/skills/lts-install/SKILL.md": "ca57ed39c76e5db3dbcf93f6816b58d3f7c1254407afd3703cb6e4f1a64258e8",
}
BEFORE_SHARED_BUDGET = {
    ".agents/skills/lts-research/SKILL.md": "2c9458bcb74b3ff307fab7836468474b6a10e759f5662f255357000a828d5818",
}
BEFORE_WST_HODGE_METHODS = {
    ".agents/skills/lts-coset-witness-lifting/SKILL.md": "06ac29cf2bdb751191d729d72fc0e56345b82c2bd38fcf5936566ddabbafb81c",
    ".agents/skills/lts-install/references/dot.md": "7b024e5b96973b57f205b1ee0341adfa6056702b97dfd76353a421ec3f7953c9",
    ".agents/skills/lts-research/SKILL.md": "7a0036a2ba5b24ac33af97d7ec6409b9c84c14a3a9437c5141e40e3cc0fdbd81",
    ".agents/skills/lts-skill-selection/SKILL.md": "8fa6578b8df64087d66fdb01d8636264696028b7e79773de57323a9ba4371a80",
    ".agents/skills/lts-skill-selection/references/handoffs.md": "5feefb9554357fe567ea0be5528abed85364564c63cfcea6f581288afc020841",
    ".agents/skills/lts-skill-selection/references/strategist.md": "4412266210b997cbc781a0ae640383e13debd687c7c6b6f0523dceaf8826e5cd",
    ".agents/skills/lts-witness-preservation/SKILL.md": "e58f3b85529b4ab0ddc94d942ca9b9cd1bb8224eef1dd82686fbdefd9ef96a51",
}
BEFORE_CFSG_REFERENCES = {
    ".agents/skills/lts-skill-selection/SKILL.md": "5fdcf4e91b5cba8dfa1ff706198890723a6d9d0e973a2b116a47a9c7195e2e56",
    ".agents/skills/lts-skill-selection/references/strategist.md": "e3711001cca9f7da12f60b7bcf9c83f003bb1c59455f553890cab0688e47c7b4",
}
BEFORE_CFSG_SPECIALIST_SKILLS = {
    ".agents/skills/lts-skill-selection/SKILL.md": "9bd38074796076842578c353ebb1c8fee35e63302c221424f854a74fb6b7855b",
    ".agents/skills/lts-skill-selection/references/strategist.md": "1b53fcc45e5f6e4d3e00d6177434d0cc97efb97fa9e442121e1f62b0d0c3e2f9",
}
BEFORE_DESK_BUSY_RETRY = {
    ".agents/skills/lts-submit/SKILL.md": "e09d44f64f6b0d4693c6aa2530b17fbcdbf052a91a2c98a58218244478eb7b3b",
}
BEFORE_DESK_BUSY = {
    ".agents/skills/lts-submit/SKILL.md": "347d120ae15c553ff1a41596df45c8de5de07d23fc09dd7bac4f9d5163354310",
}
BEFORE_SKILL_CORRECTIONS = {
    ".agents/skills/lts-coset-witness-lifting/SKILL.md": "b76db910ccc8587966d77fb6e0aebdca1e19edc816e0bc11dd7afad90ccf4626",
    ".agents/skills/lts-coset-witness-lifting/references/examples.md": "b8121a57c77a312ccab15a44bcf64764c72799542847f306e123170d6266a0c8",
    ".agents/skills/lts-coset-witness-lifting/references/sources.md": "3b2499c15c7d87eb47f3ce988dc9a90ba69c616e37acb4a0ba730d0c0107ac5e",
    ".agents/skills/lts-normal-series/references/sources.md": "3256e422bc0e8f20fc08701c4a7ddfe881e4a1cea0f1e03ae6fbef1366890275",
    ".agents/skills/lts-sylow-hall-analysis/references/examples.md": "c1a98579b758ae5cb0f676848e045ac3c785893f30974c51be782eacc809f1e3",
    ".agents/skills/lts-sylow-hall-analysis/references/sources.md": "e6c37e1716a5d5dcddac9d597d41f2527c71654d4a7cb3a9229d23bf4b134508",
    ".agents/skills/lts-witness-preservation/SKILL.md": "fb0ca417ac006a62dacf233a426e302bf62c77aa54277c1f5126ca6d3982c1ad",
    ".agents/skills/lts-witness-preservation/references/examples.md": "95157a2924dab30e0b91374dd7984b7b5678a302683ea94995e8ba85a5a2ff44",
    ".agents/skills/lts-certificate-design/SKILL.md": "0ab6b0ed1b3927f5306a9cd507f8b1f586678b67024d85a6903749685bf33428",
    ".agents/skills/lts-countercheck/SKILL.md": "7e20cdbd5c159b7bf7f1806309bd3edd18cea35ea9d50988fbcf524099eaf2ce",
    ".agents/skills/lts-lean-formalization/SKILL.md": "7e57abd4243c19a68030993ae7b4bf0ffc45e06472f3ca144c78b29c54ee2031",
}
BEFORE_FILE_WITNESS = {
    ".agents/skills/lts-computer-science/SKILL.md": "25bf429d089cf3f82311c706edc0775fd61848f1afe233219d54d16f46146a9b",
    ".agents/skills/lts-research/references/subject-cycle.md": "1142d2e37d5646ea6224d192bd896f298d21282db967559dce553fdf3b5d5975",
}
BEFORE_CS_PACKAGE = {
    ".agents/skills/lts-research/references/subject-cycle.md": "750a718210601033c2eefc5a4075f79fa0fce3e6855fe69efe25aca664e6864d",
    ".agents/skills/lts-file-witness/SKILL.md": "ef071b51c4ec840ceaa562bad22635b22e75c978cf147ab70bf386ea439e5258",
}
BEFORE_K12 = {
    ".agents/skills/lts-skill-selection/references/strategist.md": "b31ab6ddc3b643d4cffb68a197b536318420adce18ef87859dd6ea87479f0c0c",
}
BEFORE_K14 = {
    ".agents/skills/lts-witness-preservation/references/contract.md": "12ec98962de4ded617501b88030a4ef8f6b72ecc1436e73bc88ed32d36adce79",
}
BEFORE_K15 = {
    ".agents/skills/lts-mathematical-research/SKILL.md": "94e56e5b8ab4c5bfa145336a6508000ec449c17a30df49088ad26e1709ccd93f",
    ".agents/skills/lts-proof-architecture/SKILL.md": "90ccffa5a9b69f4f3705aaf274b48899d974b200fc3818a2fd51b6db69d6df00",
    ".agents/skills/lts-proof-progress/SKILL.md": "7ef9ad4fcf1a0b708d44779ac6153802946aa128b04faaa9f8339f34aa495261",
    ".agents/skills/lts-lemma-transfer/SKILL.md": "f33f183190b40f7f17746b8ba3fe99f65d783aef91d5d9f0af6e63aa215fea9f",
    ".agents/skills/lts-pattern-to-proof/SKILL.md": "dea9576f1f1818699369323c363291dedee6bb9bd20d88c453ff42385be96e55",
}
BEFORE_K16 = {
    ".agents/skills/lts-differential-reconstruction/SKILL.md": "4d738ce68cc064783494593d9de1a510fc988556555a5943a09af3d83d3be442",
    ".agents/skills/lts-earlier-together-inside/SKILL.md": "646a65bb4d77cdcf9eac524f68d1a7893ee1f6b8668fac891719a11a97edd031",
    ".agents/skills/lts-symmetry-analysis/SKILL.md": "4d1230381a99ad78d7bf0bd61c6848692eb99c6c2b2070bbf8da341d804b37c1",
    ".agents/skills/lts-structural-obstruction/SKILL.md": "5b002f9235554c6cadb5fb5e6734c9d8bb09c6210da8d7d71d30143c121fb238",
    ".agents/skills/lts-arithmetic-tensor/SKILL.md": "882e402a2dd754f4f4e8a47bc3163dff70d5d6df1aac2ef10efa00b9ac377204",
    ".agents/skills/lts-certificate-design/SKILL.md": "6988d3998ca71f4435543ca3c94ebd90eec40e79cc70cfad1c17e5cd5d143286",
    ".agents/skills/lts-arithmetic-tensor/references/index.md": "e2df9bf56d77a69d9493954f02cfa83c8562a5005b93a9360c85968bfcb7ad0f",
}
BEFORE_K17 = {
    ".agents/skills/lts-normal-series/SKILL.md": "1ddb55d5145cb2b161a8023004fc05afd0a84b11e3e9c5da8a40f94dd9f01ac9",
    ".agents/skills/lts-sylow-hall-analysis/SKILL.md": "a7d3c52e75e12880a01db8961f8739086cac054ac01bd2ee64450cfeb2b492fa",
    ".agents/skills/lts-coset-witness-lifting/SKILL.md": "63b1fc18238f759de8155c45ac6dd4957c3b3094272bd9fcd941dd97fee23e3e",
    ".agents/skills/lts-countercheck/SKILL.md": "c62c87a845509d60c72438d00b44e31b109c25d964773c6b2a1a2f9125b91552",
    ".agents/skills/lts-dead-end-handoff/SKILL.md": "a4c7743cc968b7671495ea36b40e74356847ad43200b9b166c3c09b855a99708",
    ".agents/skills/lts-skill-selection/SKILL.md": "692b45071b27dae1d33fe68328c91b400a938932c663547fd501de88e8d049f0",
}
BEFORE_K18 = {
    ".agents/skills/lts-certified-computation/SKILL.md": "28e55d995cbd660ddd8d7a1fce3e1d518d77b975d4d4c0dca10654600f11a1fc",
    ".agents/skills/lts-physics/SKILL.md": "d3ee473e5620cc506a01159de9367823f5a1ed5b023dad98137c18e6f02c3bbb",
    ".agents/skills/lts-biology/SKILL.md": "54e4ac5b2ac551f328c65397d6cb2fc61e1ed768db77daaf47f1840dd4f0c828",
    ".agents/skills/lts-interdisciplinary-review/SKILL.md": "6852b189fe31c8d75530ab575312882f4dc12dc9ffad7d178bf4b27a53f4d765",
}
BEFORE_K19 = {
    ".agents/skills/lts-computer-science/SKILL.md": "b59cb93ba5d240f6e5145dfab614a086ef0a8013ba9a12cb95c0bcc471f8b223",
    ".agents/skills/lts-file-witness/SKILL.md": "eee21cb3fb28960494f4d0b22cef9c0820065610e39ac68cab3f2190d119de2d",
    ".agents/skills/lts-chemistry/SKILL.md": "36044aedc845365edac42650b3abc308e5621958ea9e16a3b3563a032a34eebc",
    ".agents/skills/lts-neurology/SKILL.md": "76250cb1905d21bed74eb42406ce7d41b7439386cee19d70044742a2036b915b",
}
BEFORE_K20 = {
    ".agents/skills/lts-research/SKILL.md": "3f59a01230a69e8e2fc984b263b1765d8802a6fb6381fc16ae8aca4353a51923",
}
BEFORE_K21 = {
    ".agents/skills/lts-lean-formalization/SKILL.md": "836ebac1601388bd6bc5abe1acaf2464b2e9a2a339f6cd0632f20016af8387aa",
}
BEFORE_SUBJECT_CYCLE = {
    ".agents/skills/lts-research/SKILL.md": "57944f14e214e57cf640f7e567abde3897e76936a8cf86d6e5476f2d5647e960",
}
BEFORE_VERDICT_FOLLOWUP = {
    ".agents/skills/lts-certificate-design/SKILL.md": "98d4921dc063d29ae4edf9be8c15659ce0c1c88cb5874e5046385afdcde553dd",
    ".agents/skills/lts-countercheck/SKILL.md": "fa99af71c5c48cfb9623f7a651d5dacffb8228642bdf4a5d043972a65c8efb39",
    ".agents/skills/lts-lean-formalization/SKILL.md": "2200c4d71f4b82e04737889983b5fd8e0291c12999cc8ab7223651ee879b7d12",
    ".agents/skills/lts-lean-review/SKILL.md": "bd2b204fd8955e3dc3ce12baa62a4857b8cdd199c0e0ac1c496dfda1280e2c6e",
    ".agents/skills/lts-lemma-transfer/SKILL.md": "62f914622b9cb7c67bd64a32ce0aadeed3de6dd0e95344f256d8c3c205589f51",
    ".agents/skills/lts-proof-progress/SKILL.md": "b781801dad33bcc5db0093a91e9d34f8cba9e291589f6b7a9ba3cb40bde1110c",
    ".agents/skills/lts-research/SKILL.md": "34c489e3db273f5d16e7f25c948c52b73d60a3bba0e244d74029b8605225539e",
    ".agents/skills/lts-submit/SKILL.md": "9525316a80579fd5cd1f114238159b533ef5776585b7f4bc49ca2f43cccda4e0",
}
PREVIOUS = {
    ".agents/skills/lts-research/SKILL.md": "c1a60a398dae4c208265b61830fa53a3a51da2106fbebaecdbad068a80c13774",
    ".agents/skills/lts-install/SKILL.md": "3e05a9daf08d695ec660d4c98e7eb0edc4503a357f33113b65eb27bafcf9b890",
}
OLD = {
    "AGENTS.md": "1eb565cc9710f9bc37e9d88b4aa6e431f5e9395da98a67237cc8d5ad5ac00076",
    ".agents/skills/lts-research/SKILL.md": "ad8991364f6f44c106eeb851a813f9f9c9d0ed85a70858f88c0bedcbebd53f5b",
    native.GUIDE: "47da1ddb1a37b665a9a530dd179fd6fd23ce235daf65fc0b238f2344f3160e5c",
}


def validate(p):
    fields(p, DEFAULT)
    check(type(p["version"]) is int and p["version"] == 1 and type(p["publicSubmission"]) is bool,
          "Unknown project policy.")
    check(type(p["reserve"]) in (int, float) and 0 <= p["reserve"] < 100
          and type(p["seconds"]) is int and 0 < p["seconds"] <= 3600, "Invalid project limits.")
    n = p["tokens"]
    check(n is None or (type(n) is int and 10 <= n < 2**53), "Invalid token budget.")
    return p


def token_limit(*caps):
    """Keep the strictest supplied ceiling. None means no aggregate cap."""
    return min((cap for cap in caps if cap is not None), default=None)


def policy(root):
    path = project.local(root, POLICY)
    return validate(parse(path.read_bytes())) if path.exists() else LEGACY.copy()


def save(root, prefs):
    path = project.local(root, POLICY)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(canonical(validate(prefs)))
    Path(out.name).replace(path)


def interpreter(root):
    # A hint for the lead, never an executable command or a source of authority.
    project.local(root, ".lts/interpreter.txt").write_text(sys.executable+"\n", encoding="utf-8")


def last(root):
    path = project.local(root, "vault/sessions.sqlite")
    if not path.exists():
        return None
    if path.stat().st_size == 0:
        # A first failed opening can roll back the initial ledger schema.
        return None
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        row = db.execute("SELECT data FROM research_sessions ORDER BY rowid DESC LIMIT 1").fetchone()
        return parse(row[0]) if row else None


def require_closed(root):
    from .dot_mode import active as dot_active
    check(not dot_active(root), "Close or reconcile the open Dot trial first.")
    state = last(root)
    check(not state or state["closed"], "Close or reconcile the existing session first.")


def check_install(root):
    data = project.doctor(root)
    with Store(project.settings(root)) as db:
        team = db.get("team", data["team"])["settings"]
    native.inspect(root, native.files_for(team))
    for name, content in skills().items():
        check(project.local(root, name).read_bytes() == content, "Skill changed. Preview a staged upgrade.")
    return data


def smoke(path):
    source = SQLite(path)
    hit = source.search("a", 0, 1)
    return dict(revision=source.revision, pin=source.pin, querySucceeded=True, matches=hit["total"])


def outside_project(root):
    return outside_git(root) and not any((d/".lts/project.json").exists() for d in root.parents)


def install(root, changes, pages=None, preview=False):
    root = project.project_root(root)
    prefs = validate(DEFAULT | changes)
    check(outside_project(root), "Choose a private parent outside existing projects.")
    if root.exists():
        check(project.local(root, POLICY).is_file(), "Choose a new directory or use upgrade for an older project.")
        current = policy(root)
        check(all(current[k] == v for k, v in changes.items()), "Settings differ. Use configure explicitly.")
        return dict(created=False, project=str(root), checks=check_install(root), policy=current)
    check(root.parent.is_dir(), "Choose a private parent outside existing projects.")
    default_team = native.research_team()
    result = dict(project=str(root), policy=prefs, created=False, setup="codex", team=default_team["name"],
                  profile="Research", catalogue="import pages" if pages else "authorized Wiki atlas")
    if preview:
        return result
    with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
        stage = Path(tmp)/"project"
        project.initialize(stage, True)
        with Store(project.settings(stage)) as db:
            profile = db.get("profile", "deep-research")["settings"]
            profile["name"] = "Research"
            profile["routes"]["problem.search"] = ["sqlite", "snapshot", "hawktalk"]
            saved = db.save("profile", profile, source="deep-research")
            team = db.save("team", default_team)
            run = db.bind(dict(profileId=saved["id"], teamId=team["id"]), action="select")
            native.install(stage, db.get("team", run["teamId"])["settings"])
        save(stage, prefs)
        interpreter(stage)
        if pages:
            from .public import listing
            dest = stage/"workspace/discovery.sqlite"
            build(dest, listing(pages))
            result["catalogue"] = smoke(dest)
        else:
            # Exercise the actual SQLite adapter without leaving demo inputs in the workspace.
            from .catalogue import Catalogue
            path = Path(tmp)/"probe.sqlite"
            build(path, Catalogue("probe", [dict(id="a", decl="a", source="probe", status="test", text="a")]))
            check(smoke(path)["matches"] == 1, "SQLite lookup failed.")
        result.update(created=True, checks=check_install(stage))
        check(not root.exists() and outside_project(root), "Destination changed during installation.")
        stage.rename(root)
    return result


def migration_plan(source, changes):
    """Resolve the saved selection without running the old interpreter or migrating its DB."""
    project.local(source, ".lts/settings/settings.sqlite3")
    with Store(source/".lts/settings", readonly=True) as db:
        check(db.db.execute("SELECT 1 FROM selection WHERE id=1").fetchone(), "Missing project selection.")
        run = db.bind({})
        team = db.get("team", run["teamId"])
        profile = db.get("profile", run["profileId"])
    current = policy(source)
    proposed = validate(current | changes)
    hint = project.local(source, ".lts/interpreter.txt")
    old = hint.read_text("utf8").strip() if hint.is_file() else None
    files = {k: v.encode() for k, v in native.files_for(team["settings"]).items()}
    config = project.local(source, native.CONFIG)
    previous = native.files_for(team["settings"], previous=True)[native.CONFIG].encode()
    before_config = config.read_bytes() if config.is_file() else None
    block = native.server_config(old)
    direct = block.replace('"lts_research.desk_mcp"', '"lts_mcp.server"')
    full = direct.replace('"--packs", "core"', '"--role", "full"')
    restricted = full.replace('"full"]', '"solver"]\nenabled_tools = ["lts_find_problems"]')
    connected = bool(old and before_config in (files[native.CONFIG] + block.encode(),
                                               files[native.CONFIG] + direct.encode(),
                                               files[native.CONFIG] + full.encode(), previous + restricted.encode()))
    if connected:
        check(native.compatible(run["permissions"]), "Incompatible MCP grants.")
        files[native.CONFIG] += native.server_config().encode()
    files.update(skills())
    files["AGENTS.md"] = project.GUIDE.read_text("utf8").encode()
    conflicts, generated = [], {}
    for name, content in files.items():
        path = project.local(source, name)
        before = digest(path.read_bytes()) if path.is_file() else None
        after = digest(content)
        previous_lean_agent = (name == ".codex/agents/lts_lean_formalizer.toml" and
                               before == digest(content.replace(b"Return a draft or a precise blocker with evidence. If the explicitly enabled isolated local Lean CLI is ready, request a lead-run check and use its private diagnostics. Never run raw Lean, Lake, Elan or setup tools.", b"Return a static draft or a precise blocker with evidence. Never run Lean, Lake, Elan or setup tools.")))
        recognized = before == after or previous_lean_agent or (name == native.CONFIG and (connected or before_config == previous)) or any(
            name in table and before == table[name] for table in (
                BEFORE_MCP_ACTIONS, BEFORE_OFFICIAL_READS, BEFORE_KIMIHIRO_METHODS,
                BEFORE_OPEN_FOCUS,
                BEFORE_COMPACT_CERTIFICATES,
                BEFORE_MAP_GUIDE,
                BEFORE_ROOT_COMPOSITION,
                BEFORE_WST_HODGE_METHODS,
                BEFORE_MULTIPLICITY,
                BEFORE_SKILL_CORRECTIONS,
                BEFORE_FILE_WITNESS,
                BEFORE_CS_PACKAGE,
                BEFORE_K12,
                BEFORE_K14,
                BEFORE_K15,
                BEFORE_K16,
                BEFORE_K17,
                BEFORE_K18,
                BEFORE_K19,
                BEFORE_K20,
                BEFORE_K21,
                BEFORE_ARCHIVE_LOCK, BEFORE_DIRECTED_BRIEFS,
                BEFORE_SUBJECT_CYCLE, BEFORE_HOST_ROUTING, BEFORE_HOST_GUIDES, BEFORE_MATH_SOURCES, BEFORE_DEFAULT_MIX, BEFORE_DESK_FIRST, BEFORE_DELIVERY_STREAMLINE,
                BEFORE_LOCAL_LEAN, BEFORE_LTS_CONTRACT_CLEANUP,
                BEFORE_PROOF_ROUTES, BEFORE_STRUCTURAL_RECALL, BEFORE_METHOD_STRATEGY, BEFORE_STRUCTURAL_METHODS, BEFORE_SKILL_REFRESH, BEFORE_DOT_ROUND_HISTORY, BEFORE_TEMPLATE_COVERAGE,
                BEFORE_VAULT_CONTINUITY, BEFORE_DESK_EVIDENCE, BEFORE_DESK_CHECKS, BEFORE_MCP_CORE, BEFORE_AGENT_MODELS, BEFORE_DESK_OBSERVER,
                BEFORE_SHADOW_EVIDENCE, BEFORE_CHAT, OLD, PREVIOUS,
                BEFORE_SKILL_SELECTION, BEFORE_AGENT_DISCOVERY,
                BEFORE_SHARED_BUDGET,
                BEFORE_CFSG_REFERENCES, BEFORE_CFSG_SPECIALIST_SKILLS, BEFORE_DESK_BUSY_RETRY, BEFORE_DESK_BUSY, BEFORE_VERDICT_FOLLOWUP, GUIDED,
                BEFORE_TIMED_RESEARCH, BEFORE_PROBLEM_SCREEN,
                BEFORE_MIXED_DISCOVERY, BEFORE_STATEMENTS, BEFORE_OPTIONAL_CAP,
                BEFORE_11I, BEFORE_11H, BEFORE_11G, BEFORE_11F,
                BEFORE_SCOPE_REPORT,
                BEFORE_11C, BEFORE_11A, BEFORE_11B))
        if path.exists() and not recognized:
            conflicts.append(name)
        generated[name] = dict(before=before, after=after, changed=before != after)
    for path in project.local(source, ".codex/agents").glob("*.toml"):
        if path.relative_to(source).as_posix() not in files:
            conflicts.append(path.relative_to(source).as_posix())
    saved = dict(profile=profile, team=team, permissions=run["permissions"],
                 mode=run["researchMode"], strategy=run["searchStrategy"],
                 archive=shared.config(source), mcpRegistered=connected)
    preview = dict(before=dict(saved, policy=current, interpreter=old),
                   after=dict(saved, policy=proposed, interpreter=sys.executable),
                   policySource="saved" if project.local(source, POLICY).exists() else "legacy",
                   generated=generated, excluded=[".venv"])
    return files, conflicts, preview


def upgrade(source, destination, changes, apply):
    """Side-by-side migration. Source is the closed, immediately reusable rollback copy."""
    source = project.project_root(source)
    dest = project.project_root(destination)
    check(not dest.exists() and dest.parent.is_dir() and source not in dest.parents
          and outside_project(dest),
          "Choose an unused private destination outside the source.")
    marker = parse(project.local(source, ".lts/project.json").read_bytes())
    check(marker["version"] == 1, "Unsupported project marker.")
    require_closed(source)
    files, conflicts, preview = migration_plan(source, changes)
    if marker["guide"] != preview["generated"]["AGENTS.md"]["before"] and "AGENTS.md" not in conflicts:
        conflicts.append("AGENTS.md")
    prefs = preview["after"]["policy"]
    result = dict(applied=False, destination=str(dest), policy=prefs, conflicts=conflicts,
                  rollback=str(source), managed=sorted(files), preview=preview)
    if not apply or conflicts:
        return result
    # Reject redirected descendants before copying any private material.
    def ignore(folder, names):
        omitted = {".venv"} if Path(folder) == source else set()
        for name in set(names)-omitted:
            project.local(Path(folder), name)
        return omitted
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp)/"upgrade"
        shutil.copytree(source, stage, ignore=ignore)
        check(migration_plan(stage, changes)[2] == preview, "Project changed during copy.")
        for name, content in files.items():
            path = project.local(stage, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        marker["guide"] = digest(files["AGENTS.md"])
        (stage/".lts/project.json").write_bytes(canonical(marker))
        save(stage, prefs)
        interpreter(stage)
        require_closed(stage)
        result["checks"] = check_install(stage)
        require_closed(source)
        check(not dest.exists() and outside_project(dest), "Destination changed during upgrade.")
        stage.rename(dest)
    return dict(result, applied=True)
