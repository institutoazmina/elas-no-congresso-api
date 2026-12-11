# ADR-007: Rascunhos semanais locais

## Estado e contexto

**Implementada. Substitui a [ADR-001](001-weekly-substack-drafts.md).**
O Radar precisa de um rascunho para revisão editorial, mas não precisa criar
um segundo rascunho em um serviço externo.

## Decisão

Manter a coleta, cobertura, snapshot congelado, Markdown, HTML, comando,
agenda e exportação pelo admin. O estado `ready` é o destino do fluxo.
Não há autenticação, envio ou sincronização com uma plataforma de publicação.
Cobertura incompleta é registrada no relatório e indicada no conteúdo; não
impede que o rascunho local seja salvo.

Novos relatórios usam `publication_url=""` para manter a unicidade por semana
sem reutilizar os relatórios históricos daquela semana que já foram enviados.
Campos e estados antigos de entrega permanecem somente para preservar dados
e permitir inspeção no admin. A tarefa de 06:45 mantém seu nome anterior para
consumir mensagens e agendamentos persistidos no Beat, mas só congela
localmente. A tarefa antiga de prazo é inerte.

## Consequências

Não há mais publicação automática nem integração com credenciais externas.
As exportações são a saída para edição ou publicação fora do sistema; o
conteúdo salvo não recebe alterações posteriores da ingestão automaticamente.
Nenhum registro histórico ou identificador remoto é apagado na migração.
