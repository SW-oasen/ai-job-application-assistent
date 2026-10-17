from app.parsers.job_structure import extract_job_structure


def test_extracts_activities_from_tasks_heading() -> None:
    result = extract_job_structure("""
## **Tasks**
- Design and train machine learning models
- Integrate trained models into production systems
## **Requirements**
- Strong Python skills
""")
    assert [item["activity"] for item in result.activities] == [
        "Design and train machine learning models",
        "Integrate trained models into production systems",
    ]


def test_extracts_generic_you_will_activity_heading() -> None:
    result = extract_job_structure("""
**As part of the Data Platform organization, you will:**
- Design and maintain data pipelines
- Improve data reliability
""")
    assert len(result.activities) == 2


def test_extracts_activities_and_requirements_from_markdown_sections() -> None:
    content = """
# Machine Learning Engineer

## Deine Aufgaben

- Entwicklung von KI-Anwendungen für interne Prozesse
- Automatisierung datengetriebener Arbeitsabläufe

## Das bringst du mit

- Mindestens drei Jahre Erfahrung mit Python
- Idealerweise Kenntnisse in Azure

## Wir bieten

- Flexible Arbeitszeiten
"""

    result = extract_job_structure(content)

    assert [item["activity"] for item in result.activities] == [
        "Entwicklung von KI-Anwendungen für interne Prozesse",
        "Automatisierung datengetriebener Arbeitsabläufe",
    ]
    assert [item["priority"] for item in result.requirements] == [
        "must",
        "must",
        "nice_to_have",
    ]
    assert result.requirements[0]["normalized_value"] == "min_years:3"
    assert "Python" in result.requirements[1]["keywords"]
    assert all("Flexible Arbeitszeiten" not in str(item) for item in result.requirements)


def test_extracts_optional_requirements_after_du_bietest_heading() -> None:
    result = extract_job_structure("""
#### **Du bietest**
- Umfangreiche praktische Erfahrung mit Python unter Linux

**Nice to have:**
- Vertiefte Kenntnisse in Deep Learning und NLP
- Erfahrung im Finanzdienstleistungssektor
""")

    assert [item["requirement"] for item in result.requirements] == [
        "Umfangreiche praktische Erfahrung mit Python unter Linux",
        "Vertiefte Kenntnisse in Deep Learning und NLP",
        "Erfahrung im Finanzdienstleistungssektor",
    ]
    assert [item["priority"] for item in result.requirements] == [
        "should",
        "nice_to_have",
        "nice_to_have",
    ]


def test_does_not_extract_list_item_nice_to_have_label_as_requirement() -> None:
    result = extract_job_structure("""
## Requirements
- Python
- **Nice to have**

  - React/TypeScript
""")

    assert [item["requirement"] for item in result.requirements] == ["Python", "React/TypeScript"]
    assert [item["priority"] for item in result.requirements] == ["should", "nice_to_have"]


def test_extracts_benefits_separately() -> None:
    result = extract_job_structure(
        """
## Benefits
- Firmenwagen
- Getränke
"""
    )

    assert result.activities == []
    assert result.requirements == []
    assert [item["benefit"] for item in result.benefits] == ["Firmenwagen", "Getränke"]


def test_keeps_benefits_out_of_activities_for_combined_heading() -> None:
    result = extract_job_structure(
        "## Aufgaben und Benefits\n- Anforderungen an Kompetenz\n- Flexikompass"
    )
    assert result.activities == []
    assert result.requirements == []
    assert [item["benefit"] for item in result.benefits] == [
        "Anforderungen an Kompetenz", "Flexikompass"
    ]


def test_maps_my_competencies_to_requirements() -> None:
    result = extract_job_structure(
        "## Meine Kompetenzen\n- Python und SQL beherrschen"
    )
    assert result.activities == []
    assert result.requirements[0]["requirement"] == "Python und SQL beherrschen"


def test_maps_generic_competency_headings_to_requirements() -> None:
    result = extract_job_structure(
        "## Kompetenzprofil\n- Erfahrung mit Datenbanken"
    )
    assert result.activities == []
    assert result.requirements[0]["requirement"] == "Erfahrung mit Datenbanken"


def test_extracts_seniority_as_separate_requirement() -> None:
    result = extract_job_structure(
        """
## Das bringst du mit
- Mindestens drei Jahre Erfahrung mit Python
"""
    )

    assert result.requirements[0]["requirement"] == "Mindestens 3 Jahre Berufserfahrung"
    assert result.requirements[0]["category"] == "experience"
    assert result.requirements[0]["normalized_value"] == "min_years:3"
    assert result.requirements[1]["requirement"] == "Python"


def test_keeps_seniority_range_complete() -> None:
    result = extract_job_structure(
        "## Anforderungen\n- Mindestens 2 bis 3 Jahre Berufserfahrung"
    )
    assert result.requirements[0]["requirement"] == "Mindestens 2 Jahre Berufserfahrung"
    assert result.requirements[0]["normalized_value"] == "min_years:2"
    assert len(result.requirements) == 1


def test_extracts_bcg_platinion_world_of_tomorrow_sections() -> None:
    result = extract_job_structure(
        "**Präge die Welt von morgen**\n"
        "- Du konzipierst AI-getriebene Zielarchitekturen\n"
        "- Du entwickelst Toolchains für Coding Agents\n"
        "- Du entwickelst moderne Software-Delivery-Ansätze\n"
        "- Du übersetzt Business Intent in Spezifikationen\n"
        "- Du konzipierst Governance-Mechanismen\n"
        "- Du kommunizierst Architekturen und Ergebnisse\n"
        "\n"
        "**Du machst den Unterschied**\n"
        "- Abgeschlossenes Studium der Informatik oder vergleichbar\n"
        "- Hands-on Erfahrung mit AI Coding Agents\n"
        "- Kenntnisse zu Agent Loop und MCP\n"
        "- Idealerweise Erfahrung mit Langfuse oder LangChain\n"
        "- Begeisterung für komplexe digitale Herausforderungen\n"
        "- Flexibilität und Reisebereitschaft\n"
        "- Deutsch und Englisch sicher verstehen und vermitteln\n"
    )

    assert len(result.activities) == 6
    assert len(result.requirements) == 7
    assert result.requirements[3]["priority"] == "nice_to_have"


def test_repairs_bcg_mojibake_heading_before_classifying_it() -> None:
    result = extract_job_structure(
        "**Pr\u00c3\u00a4ge die Welt von morgen**\n- Entwickle AI-Systeme\n"
        "**Du machst den Unterschied**\n- Erfahrung mit Python\n"
    )

    assert [item["activity"] for item in result.activities] == ["Entwickle AI-Systeme"]
    assert [item["requirement"] for item in result.requirements] == ["Erfahrung mit Python"]


def test_keeps_experience_requirement_with_its_skill_scope_together() -> None:
    result = extract_job_structure(
        "## Dein Profil\n"
        "- Mindestens 3 Jahre Berufserfahrung in der Softwareentwicklung mit Python\n"
    )

    assert [item["requirement"] for item in result.requirements] == [
        "Mindestens 3 Jahre Berufserfahrung in der Softwareentwicklung mit Python"
    ]
    assert result.requirements[0]["normalized_value"] == "min_years:3"


def test_extracts_activities_and_requirements_from_indeed_style_headings() -> None:
    content = """
## **In this position, you'll**

- **Design and build** scalable marketing data models
- **Own production reliability** by investigating incidents end-to-end

## **About you**

- **Hands-on experience in Analytics Engineering** (typically around 3 years)
- **Strong SQL skills**, including writing readable queries
"""

    result = extract_job_structure(content)

    assert [item["activity"] for item in result.activities] == [
        "**Design and build** scalable marketing data models",
        "**Own production reliability** by investigating incidents end-to-end",
    ]
    assert len(result.requirements) == 2


def test_extracts_requirements_from_what_you_need_to_be_successful_heading() -> None:
    result = extract_job_structure(
        "## What you need to be successful\n"
        "- Experience building data products\n"
        "- Strong communication skills\n"
    )

    assert [item["requirement"] for item in result.requirements] == [
        "Experience building data products",
        "Strong communication skills",
    ]


def test_extracts_charite_style_inline_activity_and_requirement_sections() -> None:
    result = extract_job_structure(
        "Zu Ihren Aufgaben zählen die\n"
        "- Entwicklung von Data-Science-Modellen\n"
        "- Durchführung wissenschaftlicher Analysen\n"
        "Sie verfügen über\n"
        "- Sehr gute Kenntnisse in Python\n"
        "- Erfahrung mit Machine Learning\n"
    )

    assert [item["activity"] for item in result.activities] == [
        "Entwicklung von Data-Science-Modellen",
        "Durchführung wissenschaftlicher Analysen",
    ]
    assert [item["requirement"] for item in result.requirements] == [
        "Sehr gute Kenntnisse in Python",
        "Erfahrung mit Machine Learning",
    ]


def test_extracts_requirements_from_blockquoted_heading() -> None:
    result = extract_job_structure(
        "> ## **Qualifikation**\n"
        "> - Erfahrung mit Python\n"
        "> - Kenntnisse in Docker\n"
    )
    assert [item["requirement"] for item in result.requirements] == [
        "Erfahrung mit Python",
        "Kenntnisse in Docker",
    ]


def test_classifies_bold_markdown_headings() -> None:
    result = extract_job_structure(
        "## **Tätigkeiten**\n- Entwicklung von APIs\n"
        "## **Anforderungen**\n- Erfahrung mit Python\n"
        "## **Benefits**\n- Flexible Arbeitszeiten\n"
    )
    assert [item["activity"] for item in result.activities] == ["Entwicklung von APIs"]
    assert [item["requirement"] for item in result.requirements] == ["Erfahrung mit Python"]
    assert [item["benefit"] for item in result.benefits] == ["Flexible Arbeitszeiten"]


def test_extracts_activities_from_bold_inline_subheading() -> None:
    content = """
#### **Warum das zählt**

Ein Kontextabsatz ohne Bezug zu Aufgaben.

**Deine Aufgaben** Produkte entwickeln:

- Du begleitest neue Produkte von der Idee bis zum produktiven Einsatz.
- Du entwickelst APIs und Datenmodelle.

#### Das bringst du mit

- Mindestens 5 Jahre Erfahrung im Software Engineering.
"""

    result = extract_job_structure(content)

    assert [item["activity"] for item in result.activities] == [
        "Du begleitest neue Produkte von der Idee bis zum produktiven Einsatz",
        "Du entwickelst APIs und Datenmodelle",
    ]
    assert result.requirements[0]["requirement"] == "Mindestens 5 Jahre Berufserfahrung"


def test_maps_necessary_and_desirable_qualification_sections() -> None:
    result = extract_job_structure(
        """
## Qualifikation

**Folgende Qualifikationen sind notwendig:**

- Python-Kenntnisse
- Erfahrung mit Statistik

**Folgende Qualifikationen sind wünschenswert:**

- Erfahrungen im Gesundheitssektor
"""
    )

    assert [item["priority"] for item in result.requirements] == [
        "must",
        "must",
        "nice_to_have",
    ]


def test_keeps_indented_list_item_continuation() -> None:
    result = extract_job_structure(
        "## Qualifikation\n\n"
        "**Folgende Qualifikationen sind notwendig:**\n\n"
        "- Abgeschlossenes Studium in einem relevanten Fachbereich\n"
        "  *(z. B. Data Science, Informatik, Mathematik oder vergleichbar)* oder\n"
        "  vergleichbare praktische Erfahrung\n"
    )

    assert result.requirements[0]["requirement"] == (
        "Abgeschlossenes Studium in einem relevanten Fachbereich "
        "*(z. B. Data Science, Informatik, Mathematik oder vergleichbar)* oder "
        "vergleichbare praktische Erfahrung"
    )


def test_repairs_mojibake_in_german_requirement_heading() -> None:
    result = extract_job_structure(
        "## Das bringst du im Bereich Functional Test mit\n"
        "- Abgeschlossenes IT-Studium oder vergleichbare Qualifikation\n"
    )
    assert len(result.requirements) == 1


def test_extracts_activities_from_mission_heading() -> None:
    result = extract_job_structure(
        "### Deine Mission bei uns\n"
        "- Du konzipierst die Datenplattform\n"
    )
    assert result.activities[0]["activity"] == "Du konzipierst die Datenplattform"


def test_extracts_siemens_energy_activity_and_requirement_sections() -> None:
    result = extract_job_structure(
        "**Wie Sie etwas bewirken können**\n"
        "- Entwicklung von Daten- und KI-Lösungen für die Produktion\n"
        "- Analyse von Produktionsdaten\n\n"
        "**Was Sie mitbringen**\n"
        "- Abgeschlossenes Studium der Informatik oder Data Science\n"
        "- Sehr gute Programmierkenntnisse in Python und SQL\n"
    )

    assert [item["activity"] for item in result.activities] == [
        "Entwicklung von Daten- und KI-Lösungen für die Produktion",
        "Analyse von Produktionsdaten",
    ]
    assert [item["requirement"] for item in result.requirements] == [
        "Abgeschlossenes Studium der Informatik oder Data Science",
        "Sehr gute Programmierkenntnisse in Python und SQL",
    ]


def test_optional_subclause_does_not_downgrade_main_requirement() -> None:
    result = extract_job_structure(
        "## Deine Erfahrung & Skills\n"
        "- Du bringst Erfahrung mit Cloud-Plattformen (idealerweise AWS) sowie Tools wie Databricks mit\n"
        "- Du verfügst über mehrere Jahre praktische Erfahrung als Data Engineer, idealerweise in einer Cloud-Umgebung\n"
        "- Idealerweise Kenntnisse in Kubernetes\n"
    )
    assert [item["priority"] for item in result.requirements] == [
        "should",
        "should",
        "nice_to_have",
    ]


def test_switches_from_responsibilities_to_unheaded_qualification_list() -> None:
    result = extract_job_structure(
        "## Key Responsibilities\n"
        "- Build and integrate application layers and APIs\n"
        "- Own delivery from design through production support\n"
        "\n"
        "- Bachelor's degree in Computer Science or a related field\n"
        "- Proficiency in Python, Java, or TypeScript\n"
        "- Familiarity with Docker and CI/CD pipelines\n"
        "\n"
        "## What We Offer\n"
        "- Flexible working models\n"
    )

    assert [item["activity"] for item in result.activities] == [
        "Build and integrate application layers and APIs",
        "Own delivery from design through production support",
    ]
    assert [item["requirement"] for item in result.requirements] == [
        "Bachelor's degree in Computer Science or a related field",
        "Proficiency in Python, Java, or TypeScript",
        "Familiarity with Docker and CI/CD pipelines",
    ]
    assert [item["benefit"] for item in result.benefits] == ["Flexible working models"]


def test_classifies_plain_nested_headings_in_flattened_html_capture() -> None:
    result = extract_job_structure(
        "## What you bring\n"
        "The Role\n"
        "You'll Build\n"
        "- Data pipelines and orchestrated automation workflows\n"
        "- RAG systems grounded in company data\n"
        "What We're Looking For\n"
        "- Python and LLM API experience\n"
        "You Likely...\n"
        "- build things from scratch and care about reliability\n"
    )

    assert [item["activity"] for item in result.activities] == [
        "Data pipelines and orchestrated automation workflows",
        "RAG systems grounded in company data",
    ]
    assert [item["requirement"] for item in result.requirements] == [
        "Python and LLM API experience",
        "build things from scratch and care about reliability",
    ]


def test_keeps_bold_task_and_requirement_subsections() -> None:
    result = extract_job_structure(
        "## **Tasks**\n"
        "**80% Building: The core of the role**\n"
        "- Build production AI systems\n"
        "**20% Communication: Mostly internal**\n"
        "- Explain technical decisions to non-technical colleagues\n"
        "## **Requirements**\n"
        "**Important**\n"
        "- Production LLM engineering experience\n"
        "- English at working level\n"
        "**Highly valuable**\n"
        "- German language skills\n"
        "**Not required**\n"
        "- A computer science degree\n"
    )

    assert [item["activity"] for item in result.activities] == [
        "Build production AI systems",
        "Explain technical decisions to non-technical colleagues",
    ]
    assert [item["requirement"] for item in result.requirements] == [
        "Production LLM engineering experience",
        "English at working level",
        "German language skills",
    ]
    assert [item["priority"] for item in result.requirements] == [
        "must",
        "must",
        "nice_to_have",
    ]


def test_extracts_travelcircus_activity_and_profile_sections() -> None:
    """Travelcircus labels its lists as work items and profile, not tasks/requirements."""
    result = extract_job_structure(
        "#### Things you will work on\n"
        "* Build AI agents and automations: Design and deploy LLM-powered workflows.\n"
        "* Own our data pipelines: Maintain Airflow DAGs and Dockerized Python services.\n"
        "* Maintain and improve our DWH: Work across Trino, BigQuery and MongoDB.\n"
        "\n"
        "#### Your profile\n"
        "* Solid Python and SQL; you've built something real with them.\n"
        "* First hands-on experience with LLM APIs or agent frameworks.\n"
        "* Familiarity with Git, Docker and the basics of CI/CD.\n"
        "* (optional) Experience with Trino, BigQuery or MongoDB.\n"
    )

    assert [item["activity"] for item in result.activities] == [
        "Build AI agents and automations: Design and deploy LLM-powered workflows",
        "Own our data pipelines: Maintain Airflow DAGs and Dockerized Python services",
        "Maintain and improve our DWH: Work across Trino, BigQuery and MongoDB",
    ]
    assert [item["requirement"] for item in result.requirements] == [
        "Solid Python and SQL; you've built something real with them",
        "First hands-on experience with LLM APIs or agent frameworks",
        "Familiarity with Git, Docker and the basics of CI/CD",
        "(optional) Experience with Trino, BigQuery or MongoDB",
    ]
    assert result.requirements[-1]["priority"] == "nice_to_have"
