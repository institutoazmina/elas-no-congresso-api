# Radar semanal: rascunhos locais

O Radar prepara um `WeeklyReport` no PostgreSQL com snapshot, Markdown e HTML
para revisão e exportação no admin. Não integra plataformas de publicação nem
envia e-mails. Veja a [ADR-007](decisions/007-local-weekly-drafts.md).

## Preparação

Ingestão em dia nas duas casas é recomendada: a cobertura verifica baseline,
checkpoint, última execução diária e reconciliação das proposições. Cobertura
incompleta **não impede** salvar o rascunho; o texto inclui um aviso e
`is_complete=False` para revisão editorial. Ative a agenda com
`WEEKLY_NEWSLETTER_ENABLED=True` no Beat e nos workers.

| Segunda-feira (São Paulo) | Tarefa | Efeito |
| --- | --- | --- |
| 04:00 | `prepare_weekly_report` | Cria o registro em `collecting` |
| 06:35 | `finish_weekly_collection` | Congela se a cobertura estiver completa |
| 06:45 | `deliver_weekly_report` | Congela mesmo com cobertura incompleta, sem entrega externa |

O nome da última tarefa permanece por compatibilidade com mensagens e linhas
antigas do Beat. A tarefa de prazo das versões anteriores é inerte.

## Comando `weekly_newsletter`

```bash
python manage.py weekly_newsletter --dry-run                 # prévia sem escrita
python manage.py weekly_newsletter --week-start 2026-09-28  # salva localmente
python manage.py weekly_newsletter --report-id 12           # consulta sem regenerar
python manage.py weekly_newsletter --start-date 2026-09-29 --end-date 2026-10-06
```

`--format markdown|html` controla a prévia; `--refresh` atualiza históricos
oficiais apenas quando solicitado antes de congelar. Períodos manuais usam
datas inclusivas, sem data futura. Uma vez em `ready`, o relatório não é
regenerado silenciosamente; repetir o comando é idempotente. `--dry-run` não
pode ser combinado com `--refresh` ou `--report-id`.

## Workflow e admin

`newsletter-draft.yml` permite gerar o rascunho manualmente no container ou
obter uma prévia sem persistência. O resultado aparece no resumo do job.

**Newsletters → Relatórios semanais** mostra o status e a cobertura de cada
registro; a exportação Markdown/HTML em `<id>/export/<formato>/` exige permissão
de visualização. `ready` indica rascunho local disponível. Estados de entrega
antigos podem aparecer em registros históricos, mas não são mais produzidos.

O texto reúne LEGENDA, destaques e um Radar por casa, com ementa, estágio,
autoria e links oficiais. A análise editorial fica a cargo da equipe.
