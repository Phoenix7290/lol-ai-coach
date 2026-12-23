"""Curated Enemy Threat Matrix + Data Dragon auto-enrichment fallback for all ~170 champions.

Special threat tags (strictly aligned with product taxonomy):
- heavy_heal
- heavy_shield
- point_click_cc_suppress
- global_dive
- hp_tank
- anti_autoattack
"""

from __future__ import annotations

from typing import Any

from .db import Database

PRIORITY_POOL = ("MissFortune", "Kaisa", "Jax", "Trundle")


def _t(
    cid: str,
    name: str,
    archetype: str,
    ad: int,
    ap: int,
    true_pct: int,
    threats: list[str],
    counters: list[str],
    rule: str,
    pt_name: str | None = None,
) -> dict[str, Any]:
    return {
        "champion_id": cid,
        "champion_name": name,
        "display_name_pt": pt_name or name,
        "archetype": archetype,
        "damage_profile": {"ad_pct": ad, "ap_pct": ap, "true_pct": true_pct},
        "special_threats": threats,
        "counter_items": counters,
        "positioning_rule": rule,
        "source": "curated",
    }


CURATED_THREATS: list[dict[str, Any]] = [
    # --- Heavy Heal / Sustain ---
    _t("Aatrox", "Aatrox", "bruiser", 95, 0, 5, ["heavy_heal"], ["Executioner's Calling", "Mortal Reminder", "Bramble Vest"], "Desvie dos Sweetspots do Q; evite trocar dentro do R sem Anti-Cura."),
    _t("DrMundo", "Dr. Mundo", "tank", 55, 45, 0, ["heavy_heal", "hp_tank"], ["Mortal Reminder", "Blade of the Ruined King", "Lord Dominik's Regards"], "Quebre a passiva antes de CC; foque Anti-Cura + %HP.", "Dr. Mundo"),
    _t("Vladimir", "Vladimir", "mage", 0, 100, 0, ["heavy_heal", "hp_tank"], ["Morellonomicon", "Mortal Reminder", "Maw of Malmortius"], "Nunca fique agrupado no R; respeite flash+Q empoderado."),
    _t("Soraka", "Soraka", "enchanter", 0, 100, 0, ["heavy_heal"], ["Executioner's Calling", "Mortal Reminder", "Morellonomicon"], "Foque Soraka antes do carry se ela errar posicionamento."),
    _t("Yuumi", "Yuumi", "enchanter", 0, 100, 0, ["heavy_heal", "heavy_shield"], ["Mortal Reminder", "Serpent's Fang"], "Anti-cura obrigatório cedo contra carry+Yuumi."),
    _t("Sylas", "Sylas", "bruiser", 5, 95, 0, ["heavy_heal"], ["Mortal Reminder", "Morellonomicon", "Maw of Malmortius"], "Respeite W de cura; não dê ulti de alto valor (ex: Malphite/Alistar)."),
    _t("Briar", "Briar", "bruiser", 90, 5, 5, ["heavy_heal", "global_dive"], ["Mortal Reminder", "Guardian Angel", "Plated Steelcaps"], "Quebre o aggro do W com invisibilidade/ZH/knockback; desvie do R global."),
    _t("Warwick", "Warwick", "bruiser", 55, 45, 0, ["heavy_heal", "point_click_cc_suppress"], ["Quicksilver Sash", "Mortal Reminder", "Bramble Vest"], "Não fique com <50% HP isolado; guarde QSS para o R (supressão)."),
    _t("Swain", "Swain", "mage", 0, 100, 0, ["heavy_heal", "hp_tank"], ["Mortal Reminder", "Morellonomicon", "Maw of Malmortius"], "Saia do raio do R para resetar o sustain dele."),
    _t("Illaoi", "Illaoi", "bruiser", 95, 0, 5, ["heavy_heal"], ["Mortal Reminder", "Lord Dominik's Regards"], "Ande para longe quando ela ultar; desvie do E (espírito)."),
    _t("Fiora", "Fiora", "skirmisher", 65, 0, 35, ["heavy_heal", "anti_autoattack"], ["Mortal Reminder", "Plated Steelcaps", "Randuin's Omen"], "Encoste a última marca do R na parede; não entregue CC previsível no W."),
    _t("RedKayn", "Kayn", "bruiser", 90, 5, 5, ["heavy_heal"], ["Mortal Reminder", "Lord Dominik's Regards", "Guardian Angel"], "Rhaast cura baseado na vida máxima; mantenha Anti-Cura ativo."),

    # --- Heavy Shield ---
    _t("Lulu", "Lulu", "enchanter", 0, 100, 0, ["heavy_shield", "point_click_cc_suppress"], ["Serpent's Fang", "Quicksilver Sash"], "Respeite Polimorfia (W) ao mergulhar no ADC."),
    _t("Janna", "Janna", "enchanter", 0, 100, 0, ["heavy_shield"], ["Serpent's Fang"], "Jogue por ângulos laterais para não tomar Q/R de disengage."),
    _t("Karma", "Karma", "enchanter", 0, 100, 0, ["heavy_shield"], ["Serpent's Fang"], "Cuidado com o escudo em área (RE) em lutas de objetivo."),
    _t("Ivern", "Ivern", "enchanter", 0, 100, 0, ["heavy_shield"], ["Serpent's Fang", "Mortal Reminder"], "Elimine Margarida ou desvie da linha do Q."),
    _t("Sett", "Sett", "bruiser", 80, 0, 20, ["heavy_shield", "hp_tank"], ["Serpent's Fang", "Blade of the Ruined King"], "Desvie do centro do W (dano verdadeiro) com movimento lateral."),
    _t("TahmKench", "Tahm Kench", "tank", 15, 85, 0, ["heavy_shield", "hp_tank", "point_click_cc_suppress"], ["Serpent's Fang", "Blade of the Ruined King", "Mortal Reminder"], "Kite fora do alcance da língua; cuidado com o escudo cinza.", "Tahm Kench"),
    _t("Mordekaiser", "Mordekaiser", "bruiser", 5, 95, 0, ["heavy_shield", "hp_tank", "point_click_cc_suppress"], ["Serpent's Fang", "Maw of Malmortius"], "Evite ficar isolado sem dash para o E/R."),
    _t("Riven", "Riven", "skirmisher", 100, 0, 0, ["heavy_shield"], ["Plated Steelcaps", "Guardian Angel", "Serpent's Fang"], "Guarde CC/exhaust para a entrada de flash+W."),
    _t("Shen", "Shen", "tank", 45, 55, 0, ["heavy_shield", "global_dive", "anti_autoattack"], ["Serpent's Fang", "Blade of the Ruined King"], "Alinhe-se sempre considerando R global do Shen; respeite zona W (esquiva de AA)."),

    # --- Point-Click CC / Suppression ---
    _t("Malzahar", "Malzahar", "mage", 0, 100, 0, ["point_click_cc_suppress"], ["Quicksilver Sash", "Mercurial Scimitar"], "QSS é obrigatório se você for o alvo de R em lutas."),
    _t("Skarner", "Skarner", "tank", 70, 30, 0, ["point_click_cc_suppress", "hp_tank"], ["Quicksilver Sash", "Blade of the Ruined King"], "Cuidado com ângulos de parede (E) e supressão em área (R)."),
    _t("Vi", "Vi", "bruiser", 100, 0, 0, ["point_click_cc_suppress", "global_dive"], ["Guardian Angel", "Zhonya's Hourglass", "Edge of Night"], "Não avance sozinho sem Flash; R é inevitável em alcance médio."),
    _t("Nautilus", "Nautilus", "tank", 10, 90, 0, ["point_click_cc_suppress", "hp_tank"], ["Edge of Night", "Cleanse", "Quicksilver Sash"], "Fique atrás de minions/frontline contra Q; R point-click exige posicionamento recuado."),
    _t("Lissandra", "Lissandra", "mage", 0, 100, 0, ["point_click_cc_suppress"], ["Quicksilver Sash", "Maw of Malmortius", "Edge of Night"], "Mantenha distância do flash+W+R dela."),
    _t("Renekton", "Renekton", "bruiser", 95, 5, 0, ["point_click_cc_suppress", "heavy_heal"], ["Plated Steelcaps", "Mortal Reminder"], "Respeite fúria >= 50 (W atordoa e quebra escudo)."),
    _t("Pantheon", "Pantheon", "bruiser", 95, 5, 0, ["point_click_cc_suppress", "global_dive"], ["Edge of Night", "Guardian Angel", "Plated Steelcaps"], "Respeite W point-click e roaming com R global."),
    _t("Annie", "Annie", "mage", 0, 100, 0, ["point_click_cc_suppress"], ["Maw of Malmortius", "Edge of Night", "Mercury's Treads"], "Conte as 4 stacks da passiva antes de entrar em alcance de flash."),
    _t("PointNocturne", "Nocturne", "assassin", 95, 5, 0, ["global_dive"], ["Guardian Angel", "Edge of Night", "Zhonya's Hourglass"], "Fique perto de aliados quando o R apagar a visão."),

    # --- Global / Long-Range Dive ---
    _t("Nocturne", "Nocturne", "assassin", 95, 5, 0, ["global_dive"], ["Guardian Angel", "Edge of Night", "Zhonya's Hourglass"], "Nunca ande isolado em side lane quando R estiver pronto."),
    _t("Karthus", "Karthus", "mage", 0, 100, 0, ["global_dive"], ["Maw of Malmortius", "Zhonya's Hourglass", "Edge of Night"], "Avalie HP antes de recall/luta por causa do R global."),
    _t("TwistedFate", "Twisted Fate", "mage", 15, 85, 0, ["global_dive", "point_click_cc_suppress"], ["Edge of Night", "Mercury's Treads", "Quicksilver Sash"], "Respeite carta dourada + R na side lane.", "Twisted Fate"),
    _t("Galio", "Galio", "tank", 5, 95, 0, ["global_dive", "hp_tank"], ["Mercury's Treads", "Maw of Malmortius"], "Cuidado ao dar all-in em aliados do Galio após o nível 6."),
    _t("Rengar", "Rengar", "assassin", 95, 5, 0, ["global_dive"], ["Guardian Angel", "Plated Steelcaps", "Randuin's Omen"], "Fique longe de arbustos e agrupado quando o alerta do R surgir."),
    _t("Evelynn", "Evelynn", "assassin", 0, 100, 0, ["global_dive"], ["Maw of Malmortius", "Edge of Night", "Control Ward"], "Pink ward obrigatória nos flancos; recue quando o encanto aparecer."),
    _t("Talon", "Talon", "assassin", 100, 0, 0, ["global_dive"], ["Guardian Angel", "Plated Steelcaps"], "Controle visão nas paredes da jungle para antecipar o E."),
    _t("KhaZix", "Kha'Zix", "assassin", 100, 0, 0, ["global_dive"], ["Guardian Angel", "Plated Steelcaps"], "Evite ficar isolado longe de aliados ou minions.", "Kha'Zix"),

    # --- HP Tanks / Juggernauts ---
    _t("Sion", "Sion", "tank", 70, 30, 0, ["hp_tank"], ["Blade of the Ruined King", "Lord Dominik's Regards", "Liandry's Torment"], "Cuidado com Q carregado da fog; dano %HP resolve o stacking."),
    _t("Chogath", "Cho'Gath", "tank", 10, 60, 30, ["hp_tank"], ["Blade of the Ruined King", "Lord Dominik's Regards"], "Desvie do Q; cuidado com execute de dano verdadeiro no R.", "Cho'Gath"),
    _t("Ornn", "Ornn", "tank", 40, 60, 0, ["hp_tank"], ["Lord Dominik's Regards", "Blade of the Ruined King"], "Não fique próximo a paredes nem enfileirado no R."),
    _t("Malphite", "Malphite", "tank", 15, 85, 0, ["hp_tank", "anti_autoattack"], ["Edge of Night", "Maw of Malmortius", "Lord Dominik's Regards"], "Não aglomere no time; Flash/Edge of Night anulam o R."),
    _t("Ksante", "K'Sante", "tank", 75, 10, 15, ["hp_tank"], ["Lord Dominik's Regards", "Blade of the Ruined King"], "Evite lutar colado em paredes finas (R sequestra).", "K'Sante"),
    _t("Sejuani", "Sejuani", "tank", 20, 80, 0, ["hp_tank"], ["Mercury's Treads", "Lord Dominik's Regards", "Blade of the Ruined King"], "Respeite Q+R de engage quando houver melees aliados dela."),
    _t("Zac", "Zac", "tank", 5, 95, 0, ["hp_tank", "heavy_heal", "global_dive"], ["Mortal Reminder", "Lord Dominik's Regards"], "Controle visão atrás de paredes; Anti-cura contra as gosmas."),
    _t("Rammus", "Rammus", "tank", 25, 75, 0, ["hp_tank", "anti_autoattack"], ["Quicksilver Sash", "Lord Dominik's Regards", "Mercury's Treads"], "Não bata nele de W ativo sem pen/roubo de vida."),
    _t("Nasus", "Nasus", "bruiser", 80, 20, 0, ["hp_tank", "heavy_heal", "anti_autoattack"], ["Quicksilver Sash", "Mortal Reminder", "Swiftness Boots"], "W (Murchar) destrói ADCs de ataque básico; mantenha distância."),

    # --- Anti-Autoattack ---
    _t("Jax", "Jax", "skirmisher", 70, 30, 0, ["anti_autoattack"], ["Plated Steelcaps", "Frozen Heart", "Zhonya's Hourglass"], "Pare de dar auto-ataque no E (Contra-Ataque); espere o stun acabar."),
    _t("Teemo", "Teemo", "marksman", 10, 90, 0, ["anti_autoattack"], ["Oracle Lens", "Mercury's Treads", "Edge of Night"], "Não gaste skills/AA durante o Q (cego); limpe cogumelos com lente."),
    _t("Nilha", "Nilah", "marksman", 95, 0, 5, ["anti_autoattack", "heavy_heal"], ["Mortal Reminder", "Plated Steelcaps"], "Respeite o véu (W) que bloqueia auto-ataques."),
    _t("Nilah", "Nilah", "marksman", 95, 0, 5, ["anti_autoattack", "heavy_heal"], ["Mortal Reminder", "Plated Steelcaps"], "Respeite o véu (W) que bloqueia auto-ataques."),
    _t("Gwen", "Gwen", "skirmisher", 5, 65, 30, ["anti_autoattack", "heavy_heal"], ["Mortal Reminder", "Maw of Malmortius"], "Entre no W dela para causar dano se precisar contestar."),
    _t("Yasuo", "Yasuo", "skirmisher", 90, 5, 5, ["anti_autoattack", "heavy_shield"], ["Randuin's Omen", "Plated Steelcaps", "Serpent's Fang"], "Reposicione fora da Parede de Vento (W) antes de ultar."),
    _t("Samira", "Samira", "marksman", 95, 0, 5, ["anti_autoattack", "heavy_heal"], ["Mortal Reminder", "Plated Steelcaps"], "Guarde CC duro para interromper o R imediatamente."),
    _t("Braum", "Braum", "tank", 5, 95, 0, ["anti_autoattack", "hp_tank"], ["Mercury's Treads", "Serpent's Fang"], "Não ulte diretamente de frente para o escudo (E)."),

    # --- Priority Pool & Common Meta Champions ---
    _t("MissFortune", "Miss Fortune", "marksman", 90, 10, 0, [], ["Plated Steelcaps", "Randuin's Omen"], "Não fique atrás de minion com pouca vida (Q bounce); guarde CC para o R.", "Miss Fortune"),
    _t("Kaisa", "Kai'Sa", "marksman", 50, 50, 0, ["global_dive"], ["Randuin's Omen", "Maw of Malmortius"], "Evite ficar isolado (Q foca alvo único); cuidado com R em marca de plasma.", "Kai'Sa"),
    _t("Trundle", "Trundle", "bruiser", 90, 10, 0, ["heavy_heal", "hp_tank"], ["Mortal Reminder", "Blade of the Ruined King", "Swiftness Boots"], "Não lute na zona do W; evite ser o tanque mais próximo quando ele tem R."),
    _t("Jinx", "Jinx", "marksman", 95, 5, 0, [], ["Randuin's Omen", "Plated Steelcaps", "Guardian Angel"], "Negue o reset da passiva em lutas; evite tomar armadilha (E)."),
    _t("Caitlyn", "Caitlyn", "marksman", 95, 5, 0, [], ["Plated Steelcaps", "Randuin's Omen"], "Respeite alcance de 650 e linha de armadilhas em cerco."),
    _t("Jhin", "Jhin", "marksman", 95, 5, 0, [], ["Plated Steelcaps", "Randuin's Omen"], "Punir janelas de recarga e desviar do W de longo alcance."),
    _t("Vayne", "Vayne", "marksman", 60, 0, 40, ["hp_tank"], ["Edge of Night", "Frozen Heart", "Oracle Lens"], "Evite ficar perto de paredes (E Condenar)."),
    _t("Darius", "Darius", "bruiser", 75, 0, 25, ["heavy_heal"], ["Swiftness Boots", "Mortal Reminder", "Lord Dominik's Regards"], "Kite para não deixá-lo atingir 5 stacks da passiva."),
    _t("Garen", "Garen", "bruiser", 70, 0, 30, ["heavy_heal", "heavy_shield"], ["Mortal Reminder", "Lord Dominik's Regards", "Serpent's Fang"], "Respeite Q+E+R com dano verdadeiro quando estiver com pouca vida."),
    _t("Ahri", "Ahri", "mage", 0, 80, 20, [], ["Mercury's Treads", "Maw of Malmortius", "Edge of Night"], "Fique atrás de minions contra o E (Charm)."),
    _t("Syndra", "Syndra", "mage", 0, 95, 5, [], ["Maw of Malmortius", "Edge of Night", "Mercury's Treads"], "Respeite alcance do E (stun) e burst de R com esferas."),
    _t("Zed", "Zed", "assassin", 100, 0, 0, [], ["Zhonya's Hourglass", "Guardian Angel", "Plated Steelcaps"], "Use defensivo no momento que o R aparecer; respeite sombras."),
    _t("LeeSin", "Lee Sin", "bruiser", 85, 15, 0, [], ["Plated Steelcaps", "Edge of Night"], "Mantenha-se atrás da wave/frontline para evitar Q e Insec.", "Lee Sin"),
    _t("Thresh", "Thresh", "support", 10, 90, 0, ["heavy_shield"], ["Mercury's Treads", "Edge of Night"], "Desvie do Q lateralmente; respeite lanterna (W) em ganks."),
    _t("Leona", "Leona", "tank", 5, 95, 0, ["point_click_cc_suppress", "hp_tank"], ["Cleanse", "Mercury's Treads", "Quicksilver Sash"], "Respeite E+Q+R em cadeia; não fique parado em linha reta."),
]

# Remove duplicate typo entry if present
CURATED_THREATS = [t for t in CURATED_THREATS if t["champion_id"] not in ("PointNocturne", "Nilha")]


def infer_threat_from_ddragon(champ_data: dict[str, Any], patch_version: str) -> dict[str, Any]:
    """Deterministic fallback threat profile from Data Dragon champion metadata."""
    cid = champ_data.get("id", "Unknown")
    name = champ_data.get("name", cid)
    tags = [t.lower() for t in champ_data.get("tags", [])]
    info = champ_data.get("info", {})
    attack_score = int(info.get("attack", 5))
    magic_score = int(info.get("magic", 5))
    defense_score = int(info.get("defense", 5))

    if "marksman" in tags:
        archetype = "marksman"
    elif "assassin" in tags:
        archetype = "assassin"
    elif "tank" in tags:
        archetype = "tank"
    elif "mage" in tags:
        archetype = "mage"
    elif "support" in tags:
        archetype = "enchanter" if magic_score >= defense_score else "tank"
    elif "fighter" in tags:
        archetype = "bruiser"
    else:
        archetype = "specialist"

    total_stat = max(1, attack_score + magic_score)
    ad_pct = round(100 * attack_score / total_stat)
    ap_pct = 100 - ad_pct
    true_pct = 0

    special_threats: list[str] = []
    if archetype == "tank" or defense_score >= 8:
        special_threats.append("hp_tank")
    if archetype == "enchanter":
        special_threats.append("heavy_shield")

    counters: list[str] = []
    if ap_pct >= 65:
        counters.append("Maw of Malmortius")
    elif ad_pct >= 65:
        counters.append("Plated Steelcaps")
    if "hp_tank" in special_threats:
        counters.append("Lord Dominik's Regards")
    if "heavy_shield" in special_threats:
        counters.append("Serpent's Fang")
    if not counters:
        counters.append("Guardian Angel")

    rule = (
        "Respeite janelas de engage e mantenha posicionamento de alcance máximo."
        if archetype in ("marksman", "mage")
        else "Mantenha visão nos flancos e avalie build defensiva se ficar fed."
    )

    return {
        "champion_id": cid,
        "champion_name": cid,
        "display_name_pt": name,
        "archetype": archetype,
        "damage_profile": {"ad_pct": ad_pct, "ap_pct": ap_pct, "true_pct": true_pct},
        "special_threats": special_threats,
        "counter_items": counters,
        "positioning_rule": rule,
        "source": "auto",
        "patch_version": patch_version,
    }


def seed_curated_threats(db: Database, patch_version: str = "seed") -> int:
    """Seed all curated champion threat profiles."""
    for entry in CURATED_THREATS:
        item = dict(entry)
        item["patch_version"] = patch_version
        db.upsert_threat(item, overwrite_curated=True)
    return len(CURATED_THREATS)


def seed_default_builds(db: Database, patch_version: str = "seed") -> None:
    """Seed baseline patch-agnostic structural build templates for the 4-champion pool."""
    defaults = [
        {
            "champion_id": "MissFortune",
            "position": "BOTTOM",
            "style": "crit",
            "patch_version": patch_version,
            "core_items": ["Bloodthirster", "Infinity Edge", "Lord Dominik's Regards"],
            "situational_items": ["Mortal Reminder", "Rapid Firecannon", "Guardian Angel", "Mercurial Scimitar"],
            "runes": {"primary": "Precision (Press the Attack)", "secondary": "Inspiration (Magical Footwear)"},
            "sample_size": 0,
            "win_rate": 0.0,
            "notes": "Prefer Crit against 2+ tanks/bruisers or extended fights.",
        },
        {
            "champion_id": "MissFortune",
            "position": "BOTTOM",
            "style": "lethality",
            "patch_version": patch_version,
            "core_items": ["Youmuu's Ghostblade", "The Collector", "Serylda's Grudge"],
            "situational_items": ["Edge of Night", "Serpent's Fang", "Opportunity", "Guardian Angel"],
            "runes": {"primary": "Sorcery (Arcane Comet)", "secondary": "Inspiration (Biscuit Delivery)"},
            "sample_size": 0,
            "win_rate": 0.0,
            "notes": "Prefer Lethality against squishy comps for R burst and lane poke.",
        },
        {
            "champion_id": "Kaisa",
            "position": "BOTTOM",
            "style": "hybrid-onhit",
            "patch_version": patch_version,
            "core_items": ["Kraken Slayer", "Guinsoo's Rageblade", "Nashor's Tooth"],
            "situational_items": ["Zhonya's Hourglass", "Terminus", "Guardian Angel", "Wit's End"],
            "runes": {"primary": "Precision (Lethal Tempo)", "secondary": "Inspiration (Magical Footwear)"},
            "sample_size": 0,
            "win_rate": 0.0,
            "notes": "Track Q (100 bonus AD), E (100% bonus AS), and W (100 AP) evolve breakpoints.",
        },
        {
            "champion_id": "Jax",
            "position": "TOP",
            "style": "sidelane-bruiser",
            "patch_version": patch_version,
            "core_items": ["Trinity Force", "Sundered Sky", "Sterak's Gage"],
            "situational_items": ["Zhonya's Hourglass", "Frozen Heart", "Blade of the Ruined King", "Kaenic Rookern"],
            "runes": {"primary": "Precision (Lethal Tempo)", "secondary": "Resolve (Second Wind)"},
            "sample_size": 0,
            "win_rate": 0.0,
            "notes": "Prioritize Sheen spike + side-lane pressure; flex armor/MR based on top+jg threat.",
        },
        {
            "champion_id": "Trundle",
            "position": "JUNGLE",
            "style": "bruiser-tank-buster",
            "patch_version": patch_version,
            "core_items": ["Trinity Force", "Ravenous Hydra", "Frozen Heart"],
            "situational_items": ["Spirit Visage", "Dead Man's Plate", "Sterak's Gage", "Thornmail"],
            "runes": {"primary": "Precision (Lethal Tempo)", "secondary": "Inspiration (Magical Footwear)"},
            "sample_size": 0,
            "win_rate": 0.0,
            "notes": "Save R (Subjugate) for the highest-resist enemy tank/bruiser after their steroid.",
        },
    ]
    for b in defaults:
        db.upsert_build(b)
