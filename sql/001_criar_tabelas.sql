-- Tabela de conexoes: uma linha por credor (ID_CEDENTE)
CREATE SCHEMA transferencia;
GO

CREATE TABLE [transferencia].[TB_CONEXAO_REMOTA] (
    ID_CEDENTE     INT           NOT NULL PRIMARY KEY,
    NM_CEDENTE     VARCHAR(100)  NOT NULL,
    HOSTNAME       VARCHAR(255)  NOT NULL,
    USUARIO        VARCHAR(100)  NOT NULL,
    SENHA          VARCHAR(255)  NOT NULL,  -- senha ou nome do arquivo .pem em DIRETORIO_CHAVES
    PORTA_HOST     INT           NOT NULL DEFAULT 22,
    ORIGEM_CARGA   VARCHAR(500)  NULL,
    DESTINO_CARGA  VARCHAR(500)  NULL
);
GO

-- Log de execucao dos robos (auditoria + idempotencia), no banco LOGS_ROBOS
CREATE TABLE dbo.ROBO_EXECUCAO_LOG (
    ID                BIGINT IDENTITY(1,1) PRIMARY KEY,
    ID_EXECUCAO       UNIQUEIDENTIFIER NOT NULL,
    ROBO_NOME         VARCHAR(100)     NOT NULL,
    SCRIPT_NOME       VARCHAR(150)     NOT NULL,
    EVENTO_TIPO       VARCHAR(30)      NOT NULL,   -- TRANSFERENCIA | ERRO
    STATUS            VARCHAR(30)      NOT NULL,   -- SUCESSO | ERRO
    MENSAGEM          NVARCHAR(MAX)    NULL,
    ARQUIVOS          NVARCHAR(MAX)    NULL,       -- "a.csv; b.csv"
    CAMINHOS_ORIGEM   NVARCHAR(MAX)    NULL,
    CAMINHOS_DESTINO  NVARCHAR(MAX)    NULL,
    DETALHES_JSON     NVARCHAR(MAX)    NULL,
    DATA_INICIO       DATETIME2        NULL,
    DATA_FIM          DATETIME2        NULL,
    DURACAO_SEGUNDOS  FLOAT            NULL,
    HOSTNAME          VARCHAR(100)     NULL,
    USUARIO_WINDOWS   VARCHAR(100)     NULL,
    PID               INT              NULL,
    DATA_REGISTRO     DATETIME2        NOT NULL DEFAULT SYSDATETIME()
);
GO

-- Consulta de idempotencia: "o que este robo ja transferiu?"
CREATE INDEX IX_ROBO_EXECUCAO_LOG_TRANSFERIDOS
    ON dbo.ROBO_EXECUCAO_LOG (ROBO_NOME, EVENTO_TIPO, STATUS)
    INCLUDE (ARQUIVOS);
GO
