// App/Converters/BooleanConverters.cs - Conversores Avalonia

using System;
using Avalonia.Data;
using Avalonia.Data.Converters;

namespace AfiliadoPro.App.Converters;

/// <summary>
/// Inverte o valor booleano
/// </summary>
public class InverseBooleanConverter : IValueConverter
{
    public object Convert(object? value, Type targetType, object? parameter, System.Globalization.CultureInfo? culture)
    {
        if (value is bool b)
            return !b;
        return true;
    }

    public object ConvertBack(object? value, Type targetType, object? parameter, System.Globalization.CultureInfo? culture)
    {
        if (value is bool b)
            return !b;
        return false;
    }
}

/// <summary>
/// Converte booleano para string específico
/// </summary>
public class BoolToStringConverter : IValueConverter
{
    public string TrueValue { get; set; } = "Sim";
    public string FalseValue { get; set; } = "Não";

    public object Convert(object? value, Type targetType, object? parameter, System.Globalization.CultureInfo? culture)
    {
        if (value is bool b)
            return b ? TrueValue : FalseValue;
        return FalseValue;
    }

    public object ConvertBack(object? value, Type targetType, object? parameter, System.Globalization.CultureInfo? culture)
    {
        if (value is string s)
            return string.Equals(s, TrueValue, StringComparison.OrdinalIgnoreCase);
        return false;
    }
}

/// <summary>
/// Converte booleano para cor (verde para verdadeiro, vermelho para falso)
/// </summary>
public class BoolToColorConverter : IValueConverter
{
    public object Convert(object? value, Type targetType, object? parameter, System.Globalization.CultureInfo? culture)
    {
        if (value is bool b)
            return b ? "Green" : "Red";
        return "Red";
    }

    public object ConvertBack(object? value, Type targetType, object? parameter, System.Globalization.CultureInfo? culture)
    {
        if (value is string s)
            return string.Equals(s, "Green", StringComparison.OrdinalIgnoreCase);
        return false;
    }
}

/// <summary>
/// Converte string vazia ou nula para booleano (usado para habilitar/desabilitar botões)
/// </summary>
public class StringNullOrEmptyToBoolConverter : IValueConverter
{
    public object Convert(object? value, Type targetType, object? parameter, System.Globalization.CultureInfo? culture)
    {
        if (value is string s)
            return !string.IsNullOrWhiteSpace(s);
        return false;
    }

    public object ConvertBack(object? value, Type targetType, object? parameter, System.Globalization.CultureInfo? culture)
    {
        return value is bool b && b ? string.Empty : string.Empty;
    }
}