import csv
from io import BytesIO, StringIO
from zipfile import ZipFile

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse
from openpyxl import Workbook, load_workbook

from apps.propositions.models import (
    AssessmentOrganization,
    Proposition,
    PropositionAnnotation,
)

pytestmark = pytest.mark.django_db
UPLOAD = "admin:propositions_propositionannotation_import"
TEMPLATE = "admin:propositions_propositionannotation_template"
HEADERS = [
    "id",
    "nome",
    "codTipo",
    "ano",
    "ementa",
    "avaliadora",
    "comiteAnalise",
    "comiteComentario",
]


def sheet(*rows, headers=HEADERS):
    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    writer.writerows(rows)
    return SimpleUploadedFile("anotacoes.csv", buffer.getvalue().encode("utf-8-sig"))


def row(
    identifier="2196730", organization="Comitê de Validação", vote="Desfavorável", comment="Parecer"
):
    return [identifier, "PL 2016/2019", "PL", "2019", "Ementa", organization, vote, comment]


@pytest.fixture
def admin_client():
    client = Client()
    user = get_user_model().objects.create_superuser(username="admin", password="test")
    client.force_login(user)
    return client


@pytest.fixture
def proposition():
    return Proposition.objects.create(
        house="camara",
        external_id=2196730,
        type_code="PL",
        number_label="PL 2016/2019",
        number=2016,
        year=2019,
        presented_at="2019-01-01",
        ementa="Ementa",
    )


def test_csv_upload_keeps_distinct_committee_opinions_and_skips_reuploads(
    admin_client, proposition
):
    organization = AssessmentOrganization.objects.create(name="Comitê de Validação")
    PropositionAnnotation.objects.create(
        proposition=proposition, organization=organization, category="saude"
    )

    def upload():
        return admin_client.post(
            reverse(UPLOAD),
            {"file": sheet(row(comment="Primeiro"), row(vote="Favorável ", comment="Segundo"))},
        )

    response = upload()
    assert response.status_code == 302
    assert list(
        PropositionAnnotation.objects.filter(proposition=proposition)
        .order_by("pk")
        .values_list("is_favorable", "comments", "category")
    ) == [
        (None, None, "saude"),
        (False, "Primeiro", "saude"),
        (True, "Segundo", "saude"),
    ]
    assert upload().status_code == 302
    assert PropositionAnnotation.objects.count() == 3


def test_blank_xlsx_template_has_reference_columns_and_category(admin_client):
    response = admin_client.get(reverse(TEMPLATE))
    assert response.status_code == 200
    assert response["Content-Type"] == (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    workbook = load_workbook(BytesIO(response.content), read_only=True)
    assert list(workbook.active.values) == [(*HEADERS, "categoria")]
    workbook.close()


def test_xlsx_upload_accepts_numeric_ids_and_creates_new_organization(admin_client, proposition):
    workbook = Workbook()
    workbook.active.append([*HEADERS, "categoria"])
    workbook.active.append(
        [2196730.0, "PL 2016/2019", "PL", 2019.0, "Ementa", "", "Favorável", "Aprovado", "Saúde"]
    )
    data = BytesIO()
    workbook.save(data)
    response = admin_client.post(
        reverse(UPLOAD), {"file": SimpleUploadedFile("anotacoes.xlsx", data.getvalue())}
    )
    assert response.status_code == 302
    annotation = PropositionAnnotation.objects.get(proposition=proposition)
    assert annotation.organization.name == "Comitê de Validação"
    assert annotation.category == "saude"
    assert annotation.is_favorable is True
    assert annotation.comments == "Aprovado"


def test_xlsx_upload_accepts_text_decimal_ids_from_reference_sheet(admin_client, proposition):
    workbook = Workbook()
    workbook.active.append([*HEADERS, "categoria"])
    workbook.active.append(
        [
            "2196730.0",
            "PL 2016/2019",
            "PL",
            "2019.0",
            "Ementa",
            "Anis",
            "Desfavorável",
            "Não",
            "Saúde",
        ]
    )
    data = BytesIO()
    workbook.save(data)
    response = admin_client.post(
        reverse(UPLOAD), {"file": SimpleUploadedFile("anotacoes.xlsx", data.getvalue())}
    )
    assert response.status_code == 302
    assert PropositionAnnotation.objects.get(proposition=proposition).organization.name == "Anis"


def test_invalid_row_rejects_whole_upload_with_row_number(admin_client, proposition):
    response = admin_client.post(
        reverse(UPLOAD),
        {
            "file": sheet(
                [*row(comment="Boa"), "Saúde"],
                [*row(identifier="987654", comment="Inválida"), "Saúde"],
                headers=[*HEADERS, "categoria"],
            )
        },
        follow=True,
    )
    assert response.status_code == 200
    assert "Linha 3" in response.content.decode()
    assert PropositionAnnotation.objects.count() == 0
    assert AssessmentOrganization.objects.count() == 0


def test_csv_row_with_missing_column_is_reported_instead_of_crashing(admin_client, proposition):
    organization = AssessmentOrganization.objects.create(name="Comitê de Validação")
    PropositionAnnotation.objects.create(
        proposition=proposition, organization=organization, category="saude"
    )
    response = admin_client.post(
        reverse(UPLOAD),
        {"file": sheet(row()[:-1])},
        follow=True,
    )
    assert response.status_code == 200
    assert "Linha 2: número de colunas inválido" in response.content.decode()
    assert PropositionAnnotation.objects.count() == 1


def test_existing_comment_whitespace_does_not_create_duplicate(admin_client, proposition):
    organization = AssessmentOrganization.objects.create(name="Comitê de Validação")
    PropositionAnnotation.objects.create(
        proposition=proposition,
        organization=organization,
        is_favorable=False,
        comments=" Parecer ",
        category="saude",
    )
    response = admin_client.post(reverse(UPLOAD), {"file": sheet(row())}, follow=True)
    assert response.status_code == 200
    assert "0 anotação(ões) importada(s); 1 já existente(s)." in response.content.decode()
    assert PropositionAnnotation.objects.count() == 1


def test_category_is_required_for_new_organization(admin_client, proposition):
    response = admin_client.post(reverse(UPLOAD), {"file": sheet(row())}, follow=True)
    assert "Linha 2: informe categoria" in response.content.decode()
    assert PropositionAnnotation.objects.count() == 0


def test_malformed_xlsx_is_reported_instead_of_crashing(admin_client):
    data = BytesIO()
    with ZipFile(data, "w") as archive:
        archive.writestr("not-a-spreadsheet", "hello")
    response = admin_client.post(
        reverse(UPLOAD),
        {"file": SimpleUploadedFile("anotacoes.xlsx", data.getvalue())},
        follow=True,
    )
    assert response.status_code == 200
    assert "Arquivo inválido" in response.content.decode()


def test_upload_requires_add_permission_and_csrf(proposition):
    client = Client(enforce_csrf_checks=True)
    user = get_user_model().objects.create_user(username="staff", is_staff=True)
    user.user_permissions.add(Permission.objects.get(codename="view_propositionannotation"))
    client.force_login(user)
    assert client.post(reverse(UPLOAD), {"file": sheet(row())}).status_code == 403
    assert client.get(reverse(TEMPLATE)).status_code == 403
    user.user_permissions.add(Permission.objects.get(codename="add_propositionannotation"))
    client.force_login(user)
    assert client.post(reverse(UPLOAD), {"file": sheet(row())}).status_code == 403
    assert PropositionAnnotation.objects.count() == 0


def test_change_list_has_upload_dialog_and_template_link(admin_client):
    response = admin_client.get(reverse("admin:propositions_propositionannotation_changelist"))
    assert response.status_code == 200
    content = response.content.decode()
    assert 'id="open-annotation-import"' in content
    assert 'type="file"' in content
    assert reverse(UPLOAD) in content
    assert reverse(TEMPLATE) in content
