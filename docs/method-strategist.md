# Plan van aanpak — Method Strategist

> Historical design, superseded in 1.0.0rc2. Use the [current workflow](research-workflow.md) and [method guide](strategy-guide.md) for active projects.

Ik zou de Method Strategist ontwikkelen als een nieuwe methodologische laag binnen de LTS Research Engine. Het uiteindelijke doel is dat de engine steeds beter leert **hoe hij onderzoek moet doen**, welke methoden onder welke omstandigheden effectief zijn en wanneer hij zijn eigen aanpak moet heroverwegen.

Ik heb de actuele `main` van GitHub gecontroleerd. Zowel PR #139 als PR #140 is inmiddels gemerged. Daarmee hebben we een goed uitgangspunt met 22 native skills, Evolve en de nieuwe structurele onderzoeksmethoden.

Er is bovendien een belangrijke architecturale ontdekking. Je engine bevat al een `lts_strategist` die alternatieve onderzoeksroutes vergelijkt bij blokkades en uitzonderlijke problemen. Deze is beschikbaar in de Balanced- en Advanced-configuraties, maar ontbreekt in het standaardteam Research Five.

**Mijn aanbeveling is om deze bestaande rol door te ontwikkelen tot Method Strategist.** Daarmee voorkomen we dat twee agents met sterk overlappende verantwoordelijkheden ontstaan.

---

# 1. De uiteindelijke architectuur

Ik stel een hybride architectuur voor met zes samenwerkende onderdelen.

| Onderdeel | Verantwoordelijkheid |
|---|---|
| **Skill Registry** | Gestructureerde kennis over alle beschikbare skills |
| **Skill Selection** | Reguliere methodeselectie door de Lead |
| **Method Strategist** | Onafhankelijk specialistisch advies bij complex onderzoek |
| **Strategy Monitor** | Herkennen wanneer heroverweging zinvol is |
| **Evolve** | Evalueren en verbeteren van selectiegedrag |
| **Skill Discovery** | Signaleren van ontbrekende onderzoeksmethoden |

Deze onderdelen worden zo ontworpen dat eenvoudig onderzoek eenvoudig blijft.

```mermaid
flowchart TD
    A["LTS-probleem"] --> B["Lead Agent"]
    B --> C["Skill Selection"]
    D["Skill Registry"] --> C
    E["Evolve"] --> C
    F["Research Vault"] --> C

    C --> G{"Extra advies zinvol?"}
    G -->|Nee| H["Onderzoeksplan"]
    G -->|Ja| I["Method Strategist"]

    D --> I
    E --> I
    F --> I
    I --> H

    H --> J["Onderzoekende agents"]
    J --> K["Strategy Monitor"]

    K -->|Voortgang| J
    K -->|Blokkade| I
    K -->|Resultaat| L["Onafhankelijke verificatie"]

    L --> E
    L --> F
    E --> M["Skill Discovery"]
    M --> N["Verbeteringsvoorstellen"]
```

De Lead blijft eindverantwoordelijk. De Method Strategist krijgt een adviserende bevoegdheid.

Implemented optional [proof-progress feedback](proof-progress-feedback.md) provides scoped local advice and measured outcome comparisons without changing dispatch, selection or authorization.

---

# 2. Onderdeel A — Skill Registry

Dit is het fundament van de hele uitbreiding.

Momenteel kan de engine via `chat skills` een catalogus van beschikbare skills opvragen. Daarbij zijn onder andere de beschrijving en geschiktheid voor optionele Evolve-experimenten beschikbaar.

Ik wil deze catalogus inhoudelijk uitbreiden.

## 2.1 Gestructureerde metadata

Iedere onderzoeksskill krijgt een eigen machineleesbare beschrijving van zijn toepassingsmogelijkheden.

Bijvoorbeeld voor Symmetry Analysis:

```yaml
name: lts-symmetry-analysis

category: structural-reasoning

applicable_when:
  - repeated-configurations
  - equivalent-cases
  - group-actions
  - hidden-invariants
  - dynamical-systems

avoided_when:
  - routine-syntax-repair
  - direct-lemma-application

capabilities:
  - symmetry-detection
  - symmetry-reduction
  - symmetry-breaking
  - decomposition
  - invariant-discovery

preferred_roles:
  - reducer
  - strategist
  - search_engineer

complements:
  - lts-witness-preservation
  - lts-differential-reconstruction
  - lts-structural-obstruction

expected_outcomes:
  - reduction
  - decomposition
  - invariant
  - separation

stop_conditions:
  - invalid-transformation
  - insufficient-information
  - exhausted-budget

initial_cost: medium
```

De uiteindelijke opslag zou ik in JSON uitvoeren, zodat we kunnen aansluiten bij de bestaande Python-infrastructuur zonder nieuwe afhankelijkheden.

## 2.2 Verschillende typen skills

Ik zou de skills nadrukkelijk categoriseren.

| Categorie | Voorbeelden | Selectie |
|---|---|---|
| Onderzoeksmethoden | Symmetry Analysis, Arithmetic Tensor | Taakafhankelijk |
| Reconstructie | Differential Reconstruction | Taakafhankelijk |
| Reductie en bewijs | Proof Architecture, Lemma Transfer | Taakafhankelijk |
| Weerlegging | Structural Obstruction, Countercheck | Taakafhankelijk |
| Verificatie | Lean Review, Proof Coverage | Verplicht waar van toepassing |
| Coördinatie | Research, Delegation | Workflowgebonden |
| Operationeel | Install, Submit | Alleen bij relevante handelingen |
| Metacognitief | Skill Selection | Methodeselectie |

Hiermee voorkomen we dat Evolve bijvoorbeeld gaat experimenteren met het weglaten van verplichte verificatie.

## 2.3 Statische en geleerde kennis scheiden

Ik wil twee verschillende informatiebronnen hanteren.

| Statische kennis | Geleerde kennis |
|---|---|
| Waarvoor is de skill ontworpen? | Waar blijkt hij effectief? |
| Welke voorwaarden zijn vereist? | Hoe vaak helpt hij daadwerkelijk? |
| Welke combinaties zijn theoretisch interessant? | Welke combinaties werken aantoonbaar? |
| Welke fouten moet hij voorkomen? | Welke fouten heeft hij voorkomen? |
| Verwachte kostenklasse | Werkelijk gemeten kosten |

Statische kennis wordt onderdeel van de repository. Geleerde kennis blijft in je private onderzoeksomgeving.

Evolve mag de statische beschrijvingen aanvullen met advies. Wijzigingen aan de oorspronkelijke skilldefinities blijven afzonderlijk beoordeelbaar.

---

# 3. Onderdeel B — Nieuwe skill `lts-skill-selection`

Dit wordt de 23e native skill van de engine.

De Lead gebruikt deze skill voor de normale selectie van onderzoeksmethoden. De Method Strategist gebruikt dezelfde basisprocedure voor zijn onafhankelijke analyse.

Daarmee houden we één gezamenlijke methode voor skillselectie.

## 3.1 Selecteren op basis van de bewijsbelemmering

Dit is misschien wel de belangrijkste ontwerpkeuze.

Ik wil voorkomen dat de engine uitsluitend skills selecteert op basis van het wiskundige onderwerp van een probleem.

Een probleem over Collatz kan bijvoorbeeld vastlopen op:

- Een ontoereikende reductie.
- Een ontbrekende invariant.
- Een onbewijsbare tussenstelling.
- Een onvolledige gevalsonderscheiding.
- Een verborgen aanname.
- Een formeel Lean-probleem.

Voor elk van deze blokkades is een andere methode geschikt.

De centrale vraag van de selector wordt daarom:

> Welke wiskundige stap ontbreekt er momenteel om aantoonbaar verder te komen?

## 3.2 Het selectieproces

De skill doorloopt zeven stappen.

1. **Doel vaststellen**\
   Welke precieze bewering moet worden bewezen, weerlegd of gereduceerd?

2. **Blokkade identificeren**\
   Wat is de eerste ontbrekende logische of wiskundige stap?

3. **Structuur analyseren**\
   Welke eigenschappen van het probleem kunnen worden benut?

4. **Kandidaatmethoden bepalen**\
   Welke beschikbare skills kunnen rechtstreeks bijdragen aan die stap?

5. **Historische ervaringen raadplegen**\
   Zijn er relevante eerdere resultaten, mislukkingen of Evolve-vergelijkingen?

6. **Selectie maken**\
   Kies per agent een primaire methode en eventueel aanvullende methoden.

7. **Voorspelling en stopcriterium formuleren**\
   Wat moet de gekozen methode opleveren en wanneer moet zij worden losgelaten?

## 3.3 Selectieregels

Mijn voorgestelde uitgangspunten:

- Eén primaire onderzoeksmethode per agent.
- Standaard maximaal twee aanvullende methoden tegelijk.
- Verplichte verificatie valt buiten dit maximum.
- Geen verplichte keuze wanneer geen enkele skill relevant is.
- Een agent mag gemotiveerd afwijken.
- Alleen daadwerkelijk toegepaste skills tellen als gebruikt.
- Een mislukte aanpak wordt uitsluitend herhaald bij een aantoonbaar gewijzigde aanname, methode of informatiepositie.

Het maximum van twee aanvullende methoden is een instelbare beginwaarde die we later evalueren.

---

# 4. Onderdeel C — De Method Strategist-agent

De bestaande `lts_strategist` krijgt een uitgebreidere rol.

Ik zou de interne naam behouden om compatibiliteitsproblemen met bestaande configuraties, agentbestanden en historische gegevens te beperken.

De zichtbare naam wordt **Method Strategist**.

## 4.1 Takenpakket

De agent krijgt zes verantwoordelijkheden.

| Taak | Resultaat |
|---|---|
| Onafhankelijke probleemanalyse | Alternatieve interpretatie van de blokkade |
| Methodeselectie | Advies per agent |
| Blindspot-analyse | Over het hoofd geziene mogelijkheden |
| Strategiecontrole | Beoordeling van een vastgelopen aanpak |
| Methodetransfer | Toepassen van technieken uit andere onderzoeksgebieden |
| Skill Discovery | Signaleren van ontbrekende methoden |

Hij krijgt geen bevoegdheid om zelf andere agents te starten, opdrachten te claimen, instellingen te wijzigen of bijdragen in te dienen.

## 4.2 Wanneer wordt hij ingeschakeld?

Ik stel de volgende activeringsmomenten voor.

| Aanleiding | Advies |
|---|---|
| Eenvoudige formalisering | Overslaan |
| Bekende directe bewijsroute | Overslaan |
| Routinematige Lean-reparatie | Overslaan |
| Meerdere plausibele onderzoeksmethoden | Overwegen |
| Onduidelijke mathematische structuur | Overwegen |
| Zeer moeilijk open probleem | Inschakelen indien toegestaan |
| Twee wezenlijk verschillende mislukte pogingen | Heroverwegen |
| Tegenvoorbeeld voor een centrale aanname | Heroverwegen |
| Reductie blijkt informatie te verliezen | Heroverwegen |
| Onderzoek blijft dezelfde routes herhalen | Inschakelen |
| Eerder langdurig vastgelopen probleem | Inschakelen indien toegestaan |
| Ontbrekende specialistische kennis | Skill Discovery |

De activering wordt afhankelijk van het beschikbare budget, de teamconfiguratie en de onderzoeksmodus.

## 4.3 Onafhankelijkheid door twee fasen

Ik zou de Method Strategist in twee fasen laten analyseren.

### Fase A — Onafhankelijke analyse

De agent ontvangt:

- De oorspronkelijke probleemstelling.
- De exacte definities.
- Beschikbare bewezen resultaten.
- De skillcatalogus.
- De beschikbare rollen.
- Het onderzoeksbudget.

Hij ontvangt in deze fase geen voorgestelde oplossingsstrategie van de Lead.

Hij formuleert zelfstandig zijn voorkeuren.

### Fase B — Confrontatie met bestaande kennis

Vervolgens krijgt hij:

- De voorgestelde aanpak van de Lead.
- Eerdere onderzoeksresultaten uit de Vault.
- Bekende doodlopende routes.
- Relevante Evolve-informatie.

Hij beoordeelt dan expliciet:

- Waar komt zijn analyse overeen?
- Waar wijkt deze af?
- Welke nieuwe informatie verandert zijn oordeel?
- Welke mogelijkheid heeft de Lead mogelijk over het hoofd gezien?
- Welke eigen aanbeveling moet hij herzien?

Dat helpt tegen verankering en bevestigingsbias.

Om kosten te beperken zou ik deze volledige tweefasenprocedure reserveren voor complexere opdrachten.

---

# 5. Onderdeel D — Vier operationele modi

Ik zou de gebruiker controle geven over de inzet van de Method Strategist.

| Modus | Werking |
|---|---|
| `off` | Bestaande selectieprocedure blijft behouden |
| `lead` | Lead gebruikt de nieuwe selectieskill |
| `shadow` | Onafhankelijke selector adviseert zonder het lopende onderzoek te beïnvloeden |
| `adaptive` | Selector adviseert bij geschikte onderzoeksproblemen en blokkades |

Daarnaast kan de gebruiker de Method Strategist altijd expliciet aanvragen binnen de toegestane teamconfiguratie.

## Aanbevolen instellingen

| Onderzoeksmodus | Voorkeur |
|---|---|
| Quick research | Lead |
| Regulier onderzoek | Lead |
| Deep research | Adaptive |
| Persistent research | Adaptive |
| Evolve-evaluatie | Shadow of gecontroleerde vergelijking |
| Solo | Lead |

Bij bestaande installaties zou ik de huidige werking behouden totdat de nieuwe functionaliteit expliciet wordt ingeschakeld.

Na voldoende positieve evaluaties kunnen de standaardinstellingen worden heroverwogen.

---

# 6. Onderdeel E — Strategy Monitor

Dit wordt geen extra permanent actieve AI-agent. Ik zou hiervoor de bestaande observatie- en stagnatiefunctionaliteit uitbreiden.

De engine bevat al voorzieningen voor het registreren van mislukte pogingen, blokkades, onderzoeksvoortgang en aanbevelingen om een aanpak te wijzigen.

Daar bouwen we op voort.

## 6.1 Signalen voor heroverweging

De monitor kijkt onder andere naar:

- Herhaalde pogingen met dezelfde methode.
- Herhaalde fouten met dezelfde oorzaak.
- Nieuwe lemma's die de oorspronkelijke bewijsbelemmering niet verkleinen.
- Tegenstrijdige resultaten van agents.
- Terugkerende ontbrekende aannames.
- Onvoldoende voortgang ten opzichte van het resterende budget.
- Reeds eerder weerlegde hypothesen.
- Veranderingen in het oorspronkelijke probleem.

## 6.2 Mogelijke beslissingen

| Uitkomst | Betekenis |
|---|---|
| `CONTINUE` | De bestaande methode levert aantoonbare vooruitgang op |
| `REFINE` | De methode blijft geschikt, maar vereist een gerichte aanpassing |
| `COMBINE` | Een aanvullende methode kan een specifiek probleem oplossen |
| `PIVOT` | Een wezenlijk andere onderzoeksroute is gerechtvaardigd |
| `ESCALATE` | Onafhankelijke beoordeling door de Method Strategist is zinvol |
| `STOP_ROUTE` | De huidige route is aantoonbaar geblokkeerd |
| `SKILL_GAP` | Er ontbreekt mogelijk een geschikte onderzoeksmethode |

### Belangrijke beveiliging tegen eindeloze heroverweging

Ik zou standaard maximaal één openingsadvies en twee heroverwegingen per opdracht toestaan, uitsluitend wanneer het budget dat toelaat.

Een nieuwe heroverweging vereist nieuwe informatie, een nieuwe blokkade of een wezenlijk gewijzigde onderzoeksvraag.

De engine moet voorkomen dat agents voortdurend overleggen over hoe ze onderzoek zouden moeten doen, terwijl het daadwerkelijke onderzoek stilvalt.

---

# 7. Onderdeel F — Integratie met Evolve

Dit is voor mij het belangrijkste en meest innovatieve onderdeel.

Evolve kan momenteel al methoden en combinaties vergelijken en uitkomsten per rol registreren. Ik wil daar een afzonderlijke evaluatie van het **selectiebeleid** aan toevoegen.

## 7.1 Wat wordt geregistreerd?

Per selectie worden de volgende gegevens vastgelegd, voor zover observatie en opslag zijn ingeschakeld.

| Gegeven | Doel |
|---|---|
| Probleemtype | Vergelijkbare opdrachten herkennen |
| Onderzoeksfase | Openingsadvies en heroverweging onderscheiden |
| Type blokkade | Begrijpen waar een methode helpt |
| Beschikbare skills | Vaststellen welke keuzes mogelijk waren |
| Aanbevolen skills | Selectiegedrag evalueren |
| Uiteindelijk gekozen skills | Afwijkingen vaststellen |
| Werkelijk gebruikte skills | Werkelijke toepassing meten |
| Verwacht resultaat | Voorspellend vermogen beoordelen |
| Werkelijk resultaat | Effectiviteit beoordelen |
| Aanleiding tot herselectie | Timing evalueren |
| Tokenverbruik | Kosten berekenen |
| Verstreken tijd | Efficiëntie meten |
| Onafhankelijke beoordeling | Wetenschappelijke kwaliteit bewaken |
| Officiële uitkomst | Latere acceptatie vaststellen |

De engine bewaart compacte, gestructureerde motiveringen en controleerbare conclusies. Volledige interne redeneerprocessen en agenttranscripten zijn daarvoor overbodig.

## 7.2 Verschillende experimenten gescheiden houden

Ik zou Evolve vier soorten experimenten laten onderscheiden.

| Experiment | Onderzoeksvraag |
|---|---|
| **Skill Test** | Helpt deze specifieke methode? |
| **Combination Test** | Helpt deze combinatie van methoden? |
| **Selection Test** | Maakt de nieuwe selectieskill betere keuzes? |
| **Strategist Test** | Rechtvaardigt onafhankelijk advies de extra kosten? |

Deze experimenten mogen elkaar niet ongemerkt beïnvloeden.

Wanneer we onderzoeken of de Method Strategist meerwaarde heeft, moeten de beschikbare skills, het onderzoeksbudget, de overige agentrollen en de verificatievoorwaarden zoveel mogelijk gelijk blijven.

Ik zou daarom per opdracht maximaal één experimentele verandering toestaan.

Ook de adaptieve intake uit PR #139 moet tijdens dergelijke vergelijkingen gelijk worden gehouden of als afzonderlijke contextfactor worden geregistreerd.

## 7.3 Contextuele evaluatie

Een methode kan uitstekend werken voor het ene probleem en nauwelijks helpen bij een ander probleem.

Daarom wil ik resultaten kunnen groeperen op:

- Onderzoeksgebied.
- Type bewijsbelemmering.
- LTS-route.
- Moeilijkheid, voor zover vooraf betrouwbaar beschikbaar.
- Agentrol.
- Onderzoeksfase.
- Model en reasoning effort.
- Beschikbaar budget.
- Skillversie.
- Teamconfiguratie.

Daarbij is terughoudendheid nodig. Wanneer je alle gegevens tegelijkertijd uitsplitst, houd je vrijwel overal te weinig waarnemingen over.

Ik zou een hiërarchische vergelijking gebruiken.

```mermaid
flowchart TD
    A["Zelfde probleemstructuur en blokkade"] --> B{"Voldoende waarnemingen?"}
    B -->|Ja| C["Gebruik specifieke ervaringen"]
    B -->|Nee| D["Zelfde type blokkade"]
    D --> E{"Voldoende waarnemingen?"}
    E -->|Ja| F["Gebruik bredere ervaringen"]
    E -->|Nee| G["Algemene methodologische kennis"]
    G --> H["Onzekerheid expliciet vermelden"]
```

De bredere vergelijkingen dienen uitsluitend als advies. Ze worden niet gebruikt om onvoldoende vergelijkbare experimenten alsnog als bewezen succesvol te classificeren.

---

# 8. Hoe leert de Method Strategist?

Ik zou beginnen met een transparante beslisprocedure, die later verfijnd kan worden met empirische resultaten.

## 8.1 Vijf beoordelingscriteria

De selector beoordeelt iedere serieuze kandidaat op:

1. **Relevantie**\
   Sluit de methode rechtstreeks aan op het ontbrekende bewijs?

2. **Toepasbaarheid**\
   Zijn de noodzakelijke voorwaarden aanwezig?

3. **Historische effectiviteit**\
   Heeft deze methode bij vergelijkbare problemen geholpen?

4. **Aanvullende waarde**\
   Voegt de methode iets toe aan de reeds gekozen aanpak?

5. **Verwachte kosten**\
   Is de verwachte opbrengst voldoende interessant binnen het resterende budget?

Ik zou in de eerste versie nog geen vaste numerieke gewichten toekennen. Daarvoor ontbreekt momenteel voldoende betrouwbare empirische onderbouwing.

Een extreem hoge historische succesratio mag bovendien nooit een ontbrekende wiskundige toepassingsvoorwaarde compenseren.

## 8.2 Exploration versus exploitation

Evolve moet zowel bewezen methoden benutten als nieuwe mogelijkheden onderzoeken.

Ik stel hiervoor drie soorten aanbevelingen voor.

| Type | Betekenis |
|---|---|
| `ESTABLISHED` | Voldoende relevante positieve ervaringen |
| `PROMISING` | Inhoudelijk goede aansluiting, beperkte ervaringen |
| `EXPLORATORY` | Plausibele methode die nog onvoldoende is onderzocht |

Een nieuwe skill krijgt op deze manier een eerlijke kans.

Mijn voorlopige voorkeur zou zijn om maximaal 15% van de daarvoor geschikte, optionele methodeselecties te reserveren voor verkennende keuzes. Dat percentage is een experimenteel uitgangspunt en geen doel op zichzelf.

Verkennende keuzes blijven binnen het bestaande budget en mogen verplichte controles nooit verdringen.

## 8.3 Voorkomen van zelfversterkende fouten

De engine moet rekening houden met:

- Selectiebias.
- Verschillen in moeilijkheid tussen problemen.
- Ontbrekende tokenmetingen.
- Onvolledige verificatie.
- Verschillende modelversies.
- Het feit dat succesvolle agents mogelijk vaker bepaalde skills krijgen.
- Voorkeur voor bekende methoden.
- Historische gegevens die door skillwijzigingen verouderd zijn.

Een correlatie tussen skillgebruik en succes wordt als correlatie gerapporteerd. Voor uitspraken over verbetering gebruiken we gecontroleerde experimenten.

---

# 9. Shadow Mode

Deze verdient wat mij betreft een eigen ontwikkelfase.

## 9.1 Werking

In Shadow Mode maken de Lead en de Method Strategist onafhankelijk een selectie.

De Lead legt zijn keuze vast voordat hij het advies van de Method Strategist kan zien.

De Method Strategist krijgt de beschikbare informatie van datzelfde beslismoment, zonder kennis van de latere onderzoeksuitkomst.

Zijn advies wordt pas na het vastleggen van het relevante onderzoeksresultaat zichtbaar voor de Lead. Zo voorkomen we dat de Lead alsnog onbewust zijn aanpak aanpast.

```mermaid
flowchart TD
    A["Vastgelegde probleemcontext"] --> B["Selectie Lead"]
    A --> C["Onafhankelijke selectie Strategist"]

    B --> D["Werkelijk onderzoeksplan"]
    C --> E["Afgeschermd advies"]

    D --> F["Onderzoeksresultaat"]

    F --> G["Vergelijking door Observer"]
    E --> G

    G --> H["Evolve-evaluatie"]
```

Technisch is hierbij één nuance belangrijk. Een native subagent kan zijn eindresultaat automatisch terugsturen naar de Lead. Als de host geen betrouwbare afscherming ondersteunt, zou ik de onafhankelijke analyse achteraf uitvoeren met uitsluitend de vooraf vastgelegde probleemcontext.

Dat voorkomt beïnvloeding van het oorspronkelijke onderzoek.

## 9.2 Wat leren we hiervan?

- Hoe vaak komt de selector tot dezelfde keuze?
- Hoe vaak ontdekt hij relevante alternatieven?
- Hoe vaak voorziet hij een blokkade die later daadwerkelijk optreedt?
- Hoe vaak adviseert hij een ongeschikte methode?
- Hoeveel kost zijn advies?
- Welke probleemtypen rechtvaardigen een extra beoordeling?

Shadow Mode laat niet zien of een ongebruikte alternatieve strategie daadwerkelijk succesvoller zou zijn geweest. Daarvoor is de volgende fase nodig.

---

# 10. Gecontroleerde experimenten

Ik zou drie onderzoeksvarianten vergelijken.

| Variant | Architectuur |
|---|---|
| A — Baseline | Huidige Lead-selectie |
| B — Enhanced Lead | Lead met nieuwe selectieskill en metadata |
| C — Method Strategist | Enhanced Lead met onafhankelijk advies |

Hiermee kunnen we twee verschillende effecten isoleren.

- **A tegenover B** meet de waarde van de nieuwe selectieprocedure.
- **B tegenover C** meet de aanvullende waarde van de zelfstandige agent.

Dat onderscheid is cruciaal. Het zou goed kunnen dat de nieuwe selectieskill vrijwel alle gewenste verbeteringen oplevert en dat een extra agent nauwelijks nog iets toevoegt.

### Evaluatiefasen

| Fase | Voorgestelde omvang | Doel |
|---|---:|---|
| Offline synthetische tests | 60–100 casussen | Correct selectiegedrag |
| Historische replay | 50–100 geschikte eerdere situaties | Herkennen van methoden en blokkades |
| Shadow Mode | 50 geschikte opdrachten | Onafhankelijke advieskwaliteit |
| Eerste Evolve-proef | 4 + 4 per vergelijking | Vroege signalen |
| Uitgebreide vergelijking | Voorlopig minimaal 30 per variant | Praktische effectiviteit |
| Langetermijnmonitoring | Doorlopend | Terugval en veranderende omstandigheden |

Deze aantallen zijn voorgestelde startwaarden. Of er voldoende bewijs is, hangt ook af van de spreiding, vergelijkbaarheid en waargenomen effectgrootte.

Ik zou geen honderden nieuwe LTS-opdrachten uitsluitend voor experimenten claimen. De live evaluatie moet meelopen met daadwerkelijk geautoriseerd onderzoek.

## 10.1 Primaire succescriteria

Ik zou onderstaande criteria in deze volgorde prioriteren.

| Prioriteit | KPI |
|---:|---|
| 1 | Onafhankelijk bevestigde wetenschappelijke vooruitgang per miljoen tokens |
| 2 | Onafhankelijk bevestigde vooruitgang per uur |
| 3 | Officieel geaccepteerde bijdragen per miljoen tokens |
| 4 | Percentage bruikbare reducties en tegenvoorbeelden |
| 5 | Tijd tot herkenning van een aantoonbaar geblokkeerde route |
| 6 | Percentage onjuiste of overgewaardeerde conclusies |
| 7 | Extra kosten van de Method Strategist |
| 8 | Herhaling van eerder mislukte onderzoeksmethoden |

Daarbij zou ik volledige oplossingen, reducties, verbeterde grenzen en tegenvoorbeelden afzonderlijk blijven rapporteren. Anders kan het systeem zijn score kunstmatig verbeteren door vooral eenvoudige tussenresultaten te produceren.

---

# 11. Skill Discovery — de engine ontdekt zijn eigen tekortkomingen

Dit vind ik persoonlijk een van de interessantste uitbreidingen op langere termijn.

De Method Strategist moet kunnen vaststellen dat geen van de bestaande skills een bepaald probleem voldoende ondersteunt.

## 11.1 Mogelijke signalen

| Signaal | Mogelijke actie |
|---|---|
| Een terugkerend probleem zonder geschikte methode | Nieuwe skill voorstellen |
| Twee skills worden vrijwel altijd samen gebruikt | Combinatie onderzoeken |
| Eén skill bevat verschillende zelfstandige methoden | Opsplitsing onderzoeken |
| Een skill wordt vaak gekozen maar zelden toegepast | Beschrijving verbeteren |
| Een skill helpt slechts binnen een specifiek domein | Toepassingsvoorwaarden verfijnen |
| Twee skills geven tegenstrijdige instructies | Conflicterende richtlijnen herstellen |
| Een methode wordt succesvol gebruikt zonder bestaande skill | Methode documenteren |
| Een skill veroorzaakt herhaaldelijk verkeerde conclusies | Herziening of tijdelijke uitsluiting voorstellen |

Vooral de voorlaatste vind ik waardevol.

Een onderzoekende agent kan immers spontaan een effectieve methode ontwikkelen die nog nergens in je engine beschreven staat. De engine moet zulke ervaringen kunnen herkennen en bewaren.

## 11.2 Verbeteringsvoorstellen

De Method Strategist kan bijvoorbeeld het volgende voorstel opleveren:

```yaml
proposal: new-skill

candidate: lts-extremal-reasoning

observed_gap:
  - minimal-counterexample
  - extremal-configuration
  - equality-case-analysis

supporting_cases: 7
independent_roots: 5

existing_overlap:
  - lts-structural-obstruction
  - lts-mathematical-research

suggested_action: evaluate-new-skill
status: proposed
```

Bovenstaand voorbeeld is fictief.

Mijn voorstel voor de eerste signaleringsdrempel is minimaal drie onafhankelijke probleemwortels waarop een vergelijkbaar tekort is vastgesteld. Ernstige fouten in bewijscontrole mogen direct worden gemeld.

De engine maakt vervolgens een ontwikkelvoorstel met voorbeelden, vermoedelijke meerwaarde en een toetsbare hypothese.

### De ontwikkelcyclus

```mermaid
flowchart TD
    A["Onderzoekservaringen"] --> B["Terugkerende tekortkoming"]
    B --> C["Analyse Method Strategist"]
    C --> D["Vergelijk bestaande skills"]
    D --> E{"Bestaande skill uitbreiden?"}
    E -->|Ja| F["Wijzigingsvoorstel"]
    E -->|Nee| G["Voorstel nieuwe skill"]
    F --> H["Afzonderlijke beoordeling"]
    G --> H
    H --> I["Implementatie en tests"]
    I --> J["GitHub PR"]
    J --> K["Evolve-evaluatie"]
    K --> A
```

Ik zou automatische wijzigingen aan de eigen broncode en automatische merges hier nadrukkelijk buiten houden. De engine kan zelf verbeteringen voorstellen en onderbouwen. Het daadwerkelijk veranderen van de engine blijft een afzonderlijke ontwikkelhandeling.

---

# 12. Teamarchitectuur en capaciteit

Je huidige standaardteam bestaat uit vijf agents, inclusief de Lead.

| Agent | Huidige functie |
|---|---|
| Lead | Coördinatie |
| Wiki Scout | Kennis en eerdere onderzoeksresultaten |
| Reducer | Wiskundige reducties |
| Lean Formalizer | Formalisering |
| Proof Reviewer | Onafhankelijke verificatie |

Ik zou dit standaardteam intact houden.

De Method Strategist wordt een aanvullende beschikbare rol die tijdelijk kan worden ingezet binnen dezelfde capaciteitsgrens.

Daarvoor moeten we in de engine het onderscheid tussen beschikbare rollen en gelijktijdig actieve agents explicieter maken. De huidige standaardconfiguratie koppelt die twee nog vrij strikt aan elkaar.

## Voorbeeld van uitvoering met vijf plaatsen

| Fase | Lead | Plaats 2 | Plaats 3 | Plaats 4 | Plaats 5 |
|---|---|---|---|---|---|
| Oriëntatie | Lead | Wiki Scout | Strategist | Reducer | Vrij |
| Onderzoek | Lead | Wiki Scout | Reducer | Formalizer | Reviewer |
| Blokkade | Lead | Strategist | Reducer | Formalizer | Wiki Scout |
| Verificatie | Lead | Reviewer | Formalizer | Reducer | Vrij |
| Evaluatie | Lead | Observer | Vrij | Vrij | Vrij |

De werkelijke uitvoering blijft afhankelijk van de beschikbare hostcapaciteit. Bij minder plaatsen worden taken gefaseerd uitgevoerd.

De onafhankelijkheid van de Proof Reviewer blijft gewaarborgd door een frisse context en gescheiden instructies.

## Modelkeuze

Ik zou voor de Method Strategist drie configureerbare intensiteiten ondersteunen.

| Intensiteit | Gebruik |
|---|---|
| Light | Beknopte methodeselectie |
| Standard | Onafhankelijke beoordeling van complexe problemen |
| Deep | Hardnekkige blokkades en fundamenteel nieuwe strategieën |

De feitelijke modelnamen en reasoning effort blijven afkomstig uit de bestaande teamconfiguratie en geverifieerde hostmogelijkheden.

Ik zou ook onderzoeken of een goedkoper model voor methodeselectie voldoende is. Daarvoor hoeft niet automatisch het zwaarste beschikbare onderzoeksmodel te worden gebruikt.

---

# 13. Nieuwe CLI-functionaliteit

Ik zou aansluiten op de bestaande CLI-architectuur.

Onderstaande commando's zijn voorstellen en bestaan nog niet.

```bash
lts-research chat skills --details
```

Toont de uitgebreide skillcatalogus.

```bash
lts-research chat skills --role reducer
```

Toont methoden die doorgaans bij deze rol passen.

```bash
lts-research strategy preview TARGET
```

Bereidt een methodeselectie voor op basis van beschikbare gegevens.

```bash
lts-research strategy compare ROUND
```

Vergelijkt de keuzes van Lead en Method Strategist.

```bash
lts-research strategy history TARGET
```

Toont eerdere methoden, blokkades en uitkomsten.

```bash
lts-research observer strategy
```

Toont de geaggregeerde effectiviteit van de verschillende selectieprocedures.

```bash
lts-research observer skill-gaps
```

Toont terugkerende tekortkomingen en voorstellen voor verbetering.

De CLI verzorgt de gegevensverwerking, validatie en analyse. De inhoudelijke beoordeling blijft bij de native Codex-agents. Er wordt geen tweede achtergrondcontroller geïntroduceerd.

---

# 14. Token- en kostenbeheersing

Gezien de manier waarop je de engine gebruikt, zou ik dit als expliciet onderdeel van de architectuur behandelen.

## Voorgestelde maatregelen

- Compacte skillmetadata standaard beschikbaar.
- Volledige instructies uitsluitend op aanvraag laden.
- Relevante voorbeelden pas laden wanneer nodig.
- Geen volledige Vault-geschiedenis in de agentcontext.
- Hergebruik van eerder opgehaalde, nog actuele informatie.
- Geen herselectie zonder concrete aanleiding.
- Geen extra agent voor eenvoudige opdrachten.
- Advieskosten opnemen in de totale onderzoekskosten.
- Onbekend tokenverbruik expliciet onbekend laten.

### Voorlopige budgetrichtlijnen

| Onderzoeksduur | Voorgesteld strategiebudget |
|---|---:|
| 5 minuten | Alleen Lead-selectie |
| 15 minuten | Maximaal 5% van het budget |
| 30 minuten | Maximaal 8% |
| 60 minuten | Maximaal 10% |
| Langlopend onderzoek | Aanvankelijk maximaal 10% |

Dit zijn experimentele richtlijnen. De werkelijke optimale verhouding moet uit metingen blijken.

Een harde tokenlimiet is uitsluitend mogelijk wanneer de host die betrouwbaar kan meten en afdwingen. Anders wordt deze als richtlijn gerapporteerd.

---

# 15. Hoe zou dit eruitzien bij jouw eigen onderzoek?

## Voorbeeld A — Collatz

Stel dat een agent probeert oneindig veel getallen te reduceren tot een eindig aantal pariteitspatronen.

De Method Strategist kan dan adviseren:

| Stap | Skill | Onderzoeksvraag |
|---|---|---|
| 1 | Symmetry Analysis | Welke patronen zijn daadwerkelijk equivalent? |
| 2 | Witness Preservation | Behoudt de reductie alle noodzakelijke informatie? |
| 3 | Structural Obstruction | Kan de gekozen reductie fundamenteel tekortschieten? |
| 4 | Differential Reconstruction | Kunnen verschuivingen ontbrekende toestandsinformatie herstellen? |
| 5 | Pattern to Proof | Welke algemene stelling is nodig om de eindige observaties te rechtvaardigen? |

Bij een mislukte reductie kan het advies vervolgens zijn om eerst het informatieverlies exact te karakteriseren, voordat er opnieuw grootschalig wordt gerekend.

## Voorbeeld B — Faber

Stel dat een tussenhypothese door een tegenvoorbeeld wordt weerlegd.

Dan moet de Method Strategist beoordelen:

- Is alleen deze specifieke hypothese weerlegd?
- Is een volledige familie van mogelijke reducties uitgesloten?
- Welke eerdere resultaten blijven geldig?
- Kunnen we de hypothese verzwakken?
- Kan een andere representatie het tegenvoorbeeld omzeilen zonder de oorspronkelijke bewering te veranderen?
- Welke onafhankelijke bewijsroute is nog beschikbaar?

De engine bewaart vervolgens het tegenvoorbeeld én de exacte grenzen van wat daarmee is uitgesloten.

Dit is bijzonder relevant voor je recente onderzoek naar Faber R3.H2.

---

# 16. Implementatieplan in afzonderlijke PR's

Ik zou deze uitbreiding niet in één grote PR onderbrengen. De onderdelen zijn groot genoeg om onafhankelijk te implementeren en te toetsen.

| PR | Onderdeel | Omvang |
|---|---|---|
| 1 | Skill Registry en metadata | Middel |
| 2 | `lts-skill-selection` en Lead-integratie | Middel |
| 3 | Method Strategist en dynamische teaminzet | Groot |
| 4 | Shadow Mode en selectieobservaties | Groot |
| 5 | Evolve-experimenten voor selectiebeleid | Groot |
| 6 | Adaptive Mode en stagnatie-integratie | Middel |
| 7 | Skill Discovery en verbeteringsvoorstellen | Middel |
| 8 | Integrale evaluatie, configuratie en documentatie | Middel |

## PR 1 — Skill Registry

- Alle 22 bestaande native skills classificeren.
- Toepassingsvoorwaarden vastleggen.
- Complementaire methoden registreren.
- Metadata valideren.
- Compacte catalogus genereren.
- Compatibiliteit met bestaande projecten controleren.

## PR 2 — Skill Selection

- Nieuwe 23e skill.
- Selecteren op basis van bewijsbelemmeringen.
- Primaire en aanvullende methoden onderscheiden.
- Stopcriteria formuleren.
- Synthetische selectiecasussen toevoegen.
- Integreren met bestaande `chat skills` en `chat plan`.

## PR 3 — Method Strategist

- Bestaande Strategist uitbreiden.
- Beschikbare rollen loskoppelen van gelijktijdige capaciteit.
- Integratie met Research Five.
- Onafhankelijke context en gefaseerde advisering.
- Modelverificatie en budgetbewaking.
- Terugval naar Lead wanneer de specialist niet beschikbaar is.

## PR 4 — Shadow Mode

- Onafhankelijke adviezen registreren.
- Voorafgaande keuzes vastleggen.
- Beïnvloeding door latere resultaten voorkomen.
- Verschillen tussen adviezen analyseren.
- Kosten en ontbrekende gegevens registreren.

## PR 5 — Evolve

- Vergelijkingen A/B en B/C.
- Afzonderlijke experimentversies.
- Vergelijkbare onderzoeksomstandigheden afdwingen.
- Dubbele experimentele wijzigingen voorkomen.
- Advies over geschiktheid en effectiviteit.
- Terugvalmechanismen.

## PR 6 — Adaptive Mode

- Aansluiten op bestaande stagnatiesignalen.
- Dynamische activering.
- Budgetafhankelijke selectie.
- Begrensde heroverweging.
- Voorkomen van eindeloze strategiewisselingen.

## PR 7 — Skill Discovery

- Ontbrekende methoden registreren.
- Terugkerende signalen groeperen.
- Overlap en conflicten detecteren.
- Concrete verbeteringsvoorstellen genereren.
- Afzonderlijke beoordeling en ontwikkelprocedure.

## PR 8 — Integrale evaluatie

- Offline scenario's.
- Historische replay binnen toegestane private omgevingen.
- Compatibiliteit en migratie.
- Integratie met installatie en configuratie.
- Prestaties, tokenverbruik en documentatie.
- Volledige regressietests.

Iedere PR krijgt de bestaande lokale verificatieprocedure, inclusief Node-tests, Python-tests en S01–S10. GitHub Actions blijven uitgeschakeld.

---

# 17. Mijn belangrijkste ontwerpprincipes

Ik zou de volgende principes expliciet in de architectuur vastleggen.

1. **De Lead behoudt de regie.**
2. **De Method Strategist blijft adviserend.**
3. **De selectie richt zich op de ontbrekende bewijsstap.**
4. **Agents behouden ruimte voor onverwachte inzichten.**
5. **Verplichte verificatie kan nooit worden weggeselecteerd.**
6. **Alle onderzoekskosten tellen mee in de evaluatie.**
7. **Een mislukte methode is geen weerlegging van het hoofdprobleem.**
8. **Een ontbrekende meting blijft onbekend.**
9. **Evolve leert uitsluitend van geschikte, geautoriseerde gegevens.**
10. **Verbeteringsvoorstellen blijven controleerbaar en terugdraaibaar.**
11. **De engine mag adviseren dat geen enkele beschikbare skill geschikt is.**
12. **De extra complexiteit moet aantoonbaar wetenschappelijke waarde toevoegen.**

---

# 18. Mijn uiteindelijke advies

Als ik de onderdelen zou prioriteren op basis van hun verwachte opbrengst tegenover hun risico, kom ik tot het volgende oordeel.

| Onderdeel | Verwachte meerwaarde | Risico |
|---|---|---|
| Skill Registry | Zeer hoog | Laag |
| Skill Selection | Zeer hoog | Laag |
| Method Strategist | Hoog | Middel |
| Shadow Mode | Hoog | Laag |
| Evolve-selectieonderzoek | Zeer hoog | Middel |
| Adaptive Mode | Hoog | Middel |
| Skill Discovery | Zeer hoog op termijn | Middel |
| Autonome zelfmodificatie | Onvoldoende onderbouwd | Hoog |

Ik zou alle acht ontwikkelfasen voorbereiden en implementeren, maar de activering van Adaptive Mode afhankelijk maken van de resultaten van Shadow Mode en de gecontroleerde experimenten.

**Mijn ambitie voor jouw LTS Research Engine zou hiermee drie niveaus van leren omvatten.**

| Niveau | Centrale vraag |
|---|---|
| **Onderzoek** | Hoe lossen we dit probleem op? |
| **Methodologie** | Hoe bepalen we welke aanpak het meest geschikt is? |
| **Metacognitie** | Hoe herkennen en verbeteren we tekortkomingen in onze eigen manier van onderzoek doen? |

Die derde laag vind ik uiteindelijk het interessantst. Daarmee kan je engine op termijn ook ontdekken welke onderzoeksmethoden hij nog mist, welke van zijn eigen aannames structureel tekortschieten en welke nieuwe combinaties van bestaande technieken het onderzoeken waard zijn.

Dat zou voor mij de volgende wezenlijke ontwikkelingsstap zijn van de LTS Research Engine.

**Status:** uitsluitend het architectuur- en implementatieplan is uitgewerkt. Er zijn geen bestanden, instellingen, branches of PR's gewijzigd.

### WST Collatz Lab reference discovery

The built-in curated index pins [the public WST Collatz lab](https://github.com/theblobinc/Witness-State-Theory/tree/13a091b69ba54aaa2946d7d44f739b412a96578d/labs/wst-collatz-lab)
to an exact revision. It covers finite-prefix minimum realizers, modular lifting and terminal semantics, periodic blocks,
residue and descent criteria, and open or rejected approaches. Entries carry a mathematical scope, candidate skills,
evidence classification, exact source and (where identified) Lean symbols. The external lab claims are not local Lean
verdicts or approved LTS lemmas.

For a canonical Collatz target the preview automatically returns up to four matching entries for explicit gap tags;
a manual query can find relevant prior work or failures even without a method gap:

```shell
lts-research strategy preview catalogue/CollatzConjecture.collatz_conjecture.R2.H2 --gap collatz-minimum-realizer collatz-ratio-margin
lts-research strategy preview catalogue/CollatzConjecture.collatz_conjecture.R1.H2 --wst-query "periodic fixed point"
lts-research strategy preview catalogue/CollatzConjecture.collatz_conjecture --wst-query "external-refuted"
```

This list is deliberately local and selective, not a mirror of the lab's hundreds of generated files.
No executable code is downloaded or run and no private query is sent outside the project.
Discovery does not change method ranking, dispatch, permissions, evidence grades or submission gates.
Read the linked exact statement and independently rederive or compile the applicable proof before transfer.
Update the curated snapshot only after reviewing a new public revision, preserving older pinned provenance.

### Optional tail and symbolic recovery advice

Use the existing catalogue rather than a new research mode: a concrete
analytic-tail or remainder-bound gap nominates certificate-design when a
proved remainder can reduce the infinite obligation to finite checking;
finite-jet-reconstruction or discrete-recurrence nominates
differential-reconstruction; rational-symmetry-breaker or
exact-dimension-reduction nominates symmetry-analysis. Both lead and
strategist can nominate these. Unbounded claims without a remainder theorem
are not certificate-design candidates. Check applicable assumptions and
exceptional parameters, distinguish finite fits from proofs, and record
scope and the remaining obligation in the normal round handoff. No method
changes verification, submission, budget, or permission policy.

### Selective CFSG reference discovery

The packaged `cfsg_sources.json` indexes a small set of exact public
Lean declarations, not the entire CFSG library. [CFSG](https://github.com/AxiomMath/CFSG/tree/a41915e0ff87cecea74bdae2913db9b498a39c90)
is pinned at `a41915e0ff87cecea74bdae2913db9b498a39c90`, Lean 4.37.0;
[CFSG-applications](https://github.com/AxiomMath/CFSG-applications/tree/15cab20add0a9f7ebe69fa8907e8b8f20267049f)
is pinned at `15cab20add0a9f7ebe69fa8907e8b8f20267049f`, Lean 4.36.0,
with its separate corpus dependency `b74053fde8c09f763d5537cedc5270ef8a8676b0`.
The cards retain the exact theorem identifier, Git blob and source pin,
short independent summaries of assumptions, conclusion and limits, and
conditional versus unconditional **at the cited declaration's scope**.
The unconditional application variants supply the corpus inputs; a local
lemma in the conditional project may itself require no corpus premise.
LTS currently checks Lean 4.33.1: none of these declarations is assumed
importable, and a reference card is never a local/official Lean verdict.

Use an actual structural blocker, not a subject label alone:

```shell
lts-research strategy preview extra/arxiv-2509.13432/R1/H2 --gap normal-components outer-automorphism
lts-research strategy preview extra/arxiv-2509.13432.R1.H2 --gap weighted-matching double-coset --cfsg-query "flow"
lts-research strategy preview extra/arxiv-2509.13432 --cfsg-query "odd group order"
```

Explicit group-specific gap tags nominate existing symmetry-analysis,
structural-obstruction, certificate-design or witness-preservation
methods. Preview also ranks up to four matching source cards by actual
gap and local query fit. Lead/adaptive starts outside controlled trials
return matching advisory context; they do not change the lead's chosen
methods. Supply the same selected public cards to a shadow replay only
if they were already part of its frozen pre-work evidence. No automatic
reference fetch or generic Collatz trigger is introduced.

For Faber, confirm true group order, faithfulness, primitivity, exact
normal/simple factor and Sylow structure before applying the theorems.
Feit–Thompson concerns odd **group order**, not vertex degree or number
of components; Schreier concerns the outer automorphism quotient of a
nonabelian simple group. Hall–Paige, common transversals, double-coset
permutations and weighted orbital matching suggest certificate routes,
not an equivalence with Faber's sharp witness: prove the admissible
coordinates, actual row/column capacities and simultaneous lift. A
2-arc-transitive or Cayley perfect-code theorem also has specific
stronger hypotheses.

This optional local index uses only independently written summaries of
public Apache-2.0 sources. It has no download, clone, installation,
new Lean axiom, dependency, credential use, private query transfer or
submission gate. Independently inspect and re-prove/compile any transfer
under the actual target toolchain; preserve stated premises and explicit
missing obligations. Update the curated public pin only after reviewing
source versions again.


### Selective GLN/DUO structural reference discovery

The local atlas complements (does not replace) CFSG, WST Collatz discovery,
the theorem card format and existing skills. Use a precise first missing
implication:

```shell
lts-research strategy preview extra/arxiv-2509.13432/R1/H2 --gap exact-gluing seam-correction --evidence
lts-research strategy preview catalogue/CollatzConjecture.collatz_conjecture.R2.H2 --gap joint-observation temporal-observability --evidence
lts-research strategy preview demo --structural-query "Riemann 8K"
```

The first route selects Arithmetic Tensor Geometry for the lead and
Strategist: specify exact shared labels, factorization of the weights,
actual repair, well-founded decrease, charge and joint constraints.
The second selects Witness Preservation: refine actual fibers only for
the named consumer, check future word legality and prove a return or
simulation. Rank applies to a genuine finite linear map over one field;
an affine or nonlinear restriction needs its own argument.
`normalized-failure` and `rank-minor` nominate the existing structural
obstruction and symbolic rank certificate methods. `spectral-filtration`
uses ATG only on its actual spectral representation; the filtration
is not a rank or descent result. `minimal-polynomial-degree` nominates
the symbolic certificate skill but the invariant is not matrix rank.
The exact three-circles and columnwise determinant-descent cards point
to their own source premises rather than the filtration lemma.
No generic subject,
rank or symmetry match introduces atlas evidence. The bounded explicit
query is local and changes no method fit. Up to four source entries are
returned; optional `--evidence` retains the shared three-card/8 KiB bound.
Lead/adaptive starts add matching advisory context only outside trials;
no replay or shadow start retrieves new atlas evidence. Preserve the
original frozen shadow and control-A inputs.

The [knowledge guide](knowledge.md#structural-method-atlas-gln-duo-and-manual-evaluation)
lists the exact source scope and manual Riemann-8K pointer. The
[ATG](../.agents/skills/lts-arithmetic-tensor/references/gluing.md) and
[Witness Preservation](../.agents/skills/lts-witness-preservation/references/joint-observation.md)
references give genuine small Faber/Collatz examples and counterexamples.
The external sources are methodological, not evidence authority. No new
network, dataset import, model training, Evolve policy, proof gate or
delivery change is introduced. Actual scientific gain remains unmeasured.

### Private structural recall and obstruction atlas

An optional local `strategy preview TARGET --witness-query "coset section" --obstruction-atlas`
selects up to three admitted structural or obstruction candidates; omit
`--obstruction-atlas` for general structural discovery. The
[on-demand guide](../.agents/skills/lts-skill-selection/references/structural-history.md)
covers the exact current-contract query, guard comparison, scope limits,
the distinction between refuted methods and impossible families, and the
frozen shadow boundary. It complements ordinary text recall and the public
GLN/DUO/CFSG sources. Matching is typed lexical overlap with deterministic
tie-breaks, not model inference or a proof-confidence statistic. An explicit
gap query defines the primary shortlist; a typed current contract compares
declared guards and breaks ties, or provides search terms only when no
explicit query was supplied. No generic-context fallback on a miss. A
reported remaining frontier is not exhaustive.

The derived SQLite index uses only already admitted local archive note
metadata (changed blobs on existing sync) or one explicit Dot restore.
No added GitHub/LTS requests; old contracts and packets are unchanged.
Normal lead/adaptive starts outside trials can present optional local
hints. Separate observational preview does not revise an experiment,
launch a worker or change a frozen shadow replay. Nothing from the
private cards enters the public theorem evidence packet. Benchmark
cost and actual benefit independently; unknown token totals stay unknown.
