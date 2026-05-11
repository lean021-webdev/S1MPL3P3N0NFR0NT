# TecDados OSINT

Pipeline local para coletar fontes públicas, normalizar dados, extrair entidades simples e gerar uma pasta final de análise em `exports/investigacao_YYYY_MM_DD_HHMMSS/`.

## Instalação

```bash
python -m pip install -r requirements.txt
```

## Executar

```bash
python main.py --target "NOME/EMPRESA/TEMA"
```

Para validar apenas a exportação, sem acessar a rede:

```bash
python main.py --no-network --target "tecdados"
```

## Saída

Cada execução gera uma pasta em `exports/` com CSVs, JSONs, PDF simples, logs e evidências. O arquivo mais importante para auditar a coleta é `fontes_coletadas.csv`, que mostra:

- `status=ok`: fonte acessada sem exceção.
- `status=failed`: fonte falhou; a coluna `error` contém a causa.
- `registros=0`: a fonte respondeu, mas não havia dados úteis para o filtro aplicado ou o conteúdo foi descartado como ruído.

## Observações

O sistema não inventa dados quando a fonte falha. Falhas de DNS, bloqueio, retorno não textual ou páginas sem registros são preservadas nos arquivos finais para análise local.
