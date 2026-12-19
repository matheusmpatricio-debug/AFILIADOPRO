// Core/SchedulingResult.cs - Resultado do processamento de posts agendados

namespace AfiliadoPro.Core;

/// <summary>
/// Resultado do processamento de posts agendados
/// </summary>
public class SchedulingResult
{
    public bool Success { get; set; }
    public int TotalScheduled { get; set; }
    public int Published { get; set; }
    public int Failed { get; set; }
    public int Skipped { get; set; }
    public bool Canceled { get; set; }
    public string? ErrorMessage { get; set; }
}