document.addEventListener("DOMContentLoaded", () => {
  const button = document.getElementById("verify-audit");
  const output = document.getElementById("audit-result");
  button?.addEventListener("click", async () => {
    button.disabled = true;
    try {
      const result = await SauronHTTP.json("/api/auditoria/verificar/", {acceptedStatuses: [409]});
      if (result.integra) {
        const ancora = result.ancora === 'válida'
          ? 'Âncora local válida; ela pode cobrir apenas um trecho anterior da cadeia. Confira a cópia independente.'
          : result.ancora === 'ausente'
            ? 'Âncora local ausente; esta verificação não confirma uma âncora externa.'
            : 'Estado da âncora indisponível; confira a cópia independente.';
        output.textContent = `Cadeia íntegra: ${result.verificados} registros verificados. ${ancora}`;
      } else if (result.primeiro_elo_quebrado != null) {
        output.textContent = `Integridade rompida no elo ${result.primeiro_elo_quebrado}.`;
      } else {
        output.textContent = `Verificação da âncora não passou: ${result.ancora || 'motivo indisponível'}. Preserve as cópias e investigue.`;
      }
    } catch (error) {
      output.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });
});
