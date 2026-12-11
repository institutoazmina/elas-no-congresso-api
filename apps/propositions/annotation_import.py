import csv
from io import TextIOWrapper
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from django.db import transaction
from openpyxl import load_workbook

from apps.core.enums import PropositionCategory

from .models import AssessmentOrganization, Proposition, PropositionAnnotation

HEADERS = (
    "id",
    "nome",
    "codTipo",
    "ano",
    "ementa",
    "avaliadora",
    "comiteAnalise",
    "comiteComentario",
)
CATEGORY_HEADER = "categoria"
COMMITTEE = "Comitê de Validação"
MAX_ROWS = 1000


def import_annotations(upload):
    try:
        upload.seek(0)
        if upload.name.lower().endswith(".xlsx"):
            with ZipFile(upload) as archive:
                if sum(item.file_size for item in archive.infolist()) > 20 * 1024 * 1024:
                    raise ValueError("Planilha XLSX muito grande.")
            upload.seek(0)
            workbook = load_workbook(upload, read_only=True, data_only=True)
            try:
                values = workbook.active.values
                headers = list(next(values, ()))
                data = values
                rows = []
                for number, cells in enumerate(data, start=2):
                    if number > MAX_ROWS + 1:
                        raise ValueError(f"Envie no máximo {MAX_ROWS} linhas por arquivo.")
                    if len(cells) > len(headers) and any(
                        c is not None for c in cells[len(headers) :]
                    ):
                        raise ValueError(f"Linha {number}: número de colunas inválido.")
                    row = {
                        key: (
                            str(int(value))
                            if isinstance(value, float) and value.is_integer()
                            else str(value)
                            if value is not None
                            else ""
                        )
                        for key, value in zip(headers, cells, strict=False)
                    }
                    if any(value.strip() for value in row.values()):
                        rows.append((number, row))
            finally:
                workbook.close()
        else:
            reader = csv.DictReader(TextIOWrapper(upload.file, encoding="utf-8-sig", newline=""))
            headers = reader.fieldnames
            rows = []
            for number, row in enumerate(reader, start=2):
                if number > MAX_ROWS + 1:
                    raise ValueError(f"Envie no máximo {MAX_ROWS} linhas por arquivo.")
                if None in row or any(value is None for value in row.values()):
                    raise ValueError(f"Linha {number}: número de colunas inválido.")
                if any(value and value.strip() for value in row.values()):
                    rows.append((number, row))
        if headers not in (list(HEADERS), [*HEADERS, CATEGORY_HEADER]):
            raise ValueError(
                "Cabeçalhos inválidos. Use a planilha modelo (ou as oito colunas originais)."
            )
    except (UnicodeError, csv.Error, BadZipFile, KeyError, OSError, ParseError) as exc:
        raise ValueError("Arquivo inválido. Envie um CSV UTF-8 ou XLSX válido.") from exc

    if not rows:
        raise ValueError("A planilha não contém anotações.")

    for number, row in rows:
        identifier = row["id"].strip()
        if identifier.endswith(".0"):
            identifier = identifier[:-2]
        if (
            not identifier.isascii()
            or not identifier.isdecimal()
            or len(identifier) > 19
            or int(identifier) > 9223372036854775807
        ):
            raise ValueError(f"Linha {number}: id de proposição inválido.")
        row["id"] = str(int(identifier))

    propositions = {
        str(proposition.external_id): proposition
        for proposition in Proposition.objects.filter(
            house="camara", external_id__in=[row["id"] for _, row in rows]
        )
    }
    existing = list(
        PropositionAnnotation.objects.filter(proposition__in=propositions.values())
        .select_related("organization")
        .only("proposition_id", "organization__name", "is_favorable", "comments", "category")
    )
    categories = {}
    known = set()
    for annotation in existing:
        name = annotation.organization.name
        categories.setdefault((annotation.proposition_id, name), set()).add(annotation.category)
        known.add(
            (
                annotation.proposition_id,
                name,
                annotation.is_favorable,
                annotation.comments.strip() if annotation.comments else "",
                annotation.category,
            )
        )

    prepared = []
    for number, row in rows:
        identifier = row["id"].strip()
        proposition = propositions.get(identifier)
        if not proposition:
            raise ValueError(f"Linha {number}: proposição {identifier} não encontrada na Câmara.")
        organization = row["avaliadora"].strip() or COMMITTEE
        vote = row["comiteAnalise"].strip().casefold()
        if vote not in ("favorável", "desfavorável"):
            raise ValueError(f"Linha {number}: comiteAnalise deve ser Favorável ou Desfavorável.")
        category = (row.get(CATEGORY_HEADER) or "").strip()
        if category:
            labels = {label.casefold(): value for value, label in PropositionCategory.choices}
            category = labels.get(category.casefold(), category)
            if category not in PropositionCategory.values:
                raise ValueError(f"Linha {number}: categoria inválida.")
        else:
            previous = categories.get((proposition.pk, organization), set())
            if len(previous) != 1:
                raise ValueError(
                    f"Linha {number}: informe categoria para {identifier} e {organization}."
                )
            category = next(iter(previous))
        comment = row["comiteComentario"].strip()
        key = (proposition.pk, organization, vote == "favorável", comment, category)
        if key not in known:
            prepared.append((proposition, organization, vote == "favorável", comment, category))
            known.add(key)

    with transaction.atomic():
        organizations = {
            org.name: org
            for org in AssessmentOrganization.objects.filter(
                name__in={name for _, name, _, _, _ in prepared}
            )
        }
        for proposition, name, favorable, comment, category in prepared:
            if name not in organizations:
                organizations[name] = AssessmentOrganization.objects.create(name=name)
            PropositionAnnotation.objects.create(
                proposition=proposition,
                organization=organizations[name],
                is_favorable=favorable,
                assessment_score=1 if favorable else -1,
                category=category,
                comments=comment,
            )
    return len(prepared), len(rows) - len(prepared)
