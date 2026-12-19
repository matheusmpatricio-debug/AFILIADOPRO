// Platform/Windows/WindowsCredentialStore.cs - Implementação do Credential Store para Windows usando DPAPI via P/Invoke

using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;

namespace AfiliadoPro.Platform.Windows;

/// <summary>
/// Implementação do ICredentialStore usando DPAPI (Data Protection API) do Windows
/// Armazena credenciais de forma criptografada pelo sistema operacional
/// </summary>
public class WindowsCredentialStore : global::AfiliadoPro.Core.ICredentialStore
{
    private const string APPLICATION_NAME = "AfiliadoPro";
    private readonly string _credentialsDirectory;

    public WindowsCredentialStore()
    {
        // Usar pasta de dados do usuário (não a pasta de instalação)
        var appData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        _credentialsDirectory = Path.Combine(appData, APPLICATION_NAME, "credentials");

        if (!Directory.Exists(_credentialsDirectory))
        {
            Directory.CreateDirectory(_credentialsDirectory);
        }
    }

    public bool SaveToken(string key, string token)
    {
        if (string.IsNullOrEmpty(key) || string.IsNullOrEmpty(token))
            return false;

        try
        {
            var encryptedToken = ProtectData(Convert.ToBase64String(Encoding.UTF8.GetBytes(token)));
            var filePath = GetCredentialFilePath(key);

            File.WriteAllText(filePath, encryptedToken);
            return true;
        }
        catch (Exception ex)
        {
            System.Diagnostics.Debug.WriteLine($"[WindowsCredentialStore] Erro ao salvar credencial: {ex.Message}");
            return false;
        }
    }

    public string? GetToken(string key)
    {
        if (string.IsNullOrEmpty(key))
            return null;

        try
        {
            var filePath = GetCredentialFilePath(key);

            if (!File.Exists(filePath))
                return null;

            var encryptedToken = File.ReadAllText(filePath);
            var decryptedToken = UnprotectData(encryptedToken);

            if (decryptedToken == null)
                return null;

            var tokenBytes = Convert.FromBase64String(decryptedToken);
            return Encoding.UTF8.GetString(tokenBytes);
        }
        catch (Exception ex)
        {
            System.Diagnostics.Debug.WriteLine($"[WindowsCredentialStore] Erro ao recuperar credencial: {ex.Message}");
            return null;
        }
    }

    public bool HasToken(string key)
    {
        if (string.IsNullOrEmpty(key))
            return false;

        try
        {
            var filePath = GetCredentialFilePath(key);
            return File.Exists(filePath);
        }
        catch
        {
            return false;
        }
    }

    public bool DeleteToken(string key)
    {
        if (string.IsNullOrEmpty(key))
            return false;

        try
        {
            var filePath = GetCredentialFilePath(key);

            if (File.Exists(filePath))
            {
                File.Delete(filePath);
            }

            return true;
        }
        catch (Exception ex)
        {
            System.Diagnostics.Debug.WriteLine($"[WindowsCredentialStore] Erro ao deletar credencial: {ex.Message}");
            return false;
        }
    }

    private string GetCredentialFilePath(string key)
    {
        // Usar hash do key para o nome do arquivo (evita caracteres problemáticos)
        using var sha256 = System.Security.Cryptography.SHA256.Create();
        var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(key));
        var fileName = Convert.ToBase64String(hash);
        // Substituir caracteres que podem causar problemas em nomes de arquivo
        fileName = fileName.Replace('/', '_').Replace('\\', '_').Replace('+', '-');

        return Path.Combine(_credentialsDirectory, fileName + ".cred");
    }

    private string ProtectData(string data)
    {
        var dataBytes = Encoding.UTF8.GetBytes(data);
        var inputBlob = CreateDataBlob(dataBytes);

        if (!DpApi.CryptProtectData(ref inputBlob, null, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero, DpApi.CRYPTPROTECT_UI_FORBIDDEN, out var outputBlob))
        {
            LocalFree(inputBlob.pbData);
            throw new Exception("Falha ao proteger dados com DPAPI");
        }

        var result = Convert.ToBase64String(BytesFromDataBlob(outputBlob));

        // Liberar memória
        LocalFree(inputBlob.pbData);
        if (outputBlob.pbData != IntPtr.Zero)
        {
            LocalFree(outputBlob.pbData);
        }

        return result;
    }

    private string? UnprotectData(string protectedDataBase64)
    {
        try
        {
            var protectedBytes = Convert.FromBase64String(protectedDataBase64);
            var inputBlob = CreateDataBlob(protectedBytes);

            if (!DpApi.CryptUnprotectData(ref inputBlob, out var dataDesc, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero, DpApi.CRYPTPROTECT_UI_FORBIDDEN, out var outputBlob))
            {
                LocalFree(inputBlob.pbData);
                return null;
            }

            var result = Encoding.UTF8.GetString(BytesFromDataBlob(outputBlob));

            // Liberar memória
            LocalFree(inputBlob.pbData);
            if (dataDesc != IntPtr.Zero)
            {
                LocalFree(dataDesc);
            }
            if (outputBlob.pbData != IntPtr.Zero)
            {
                LocalFree(outputBlob.pbData);
            }

            return result;
        }
        catch
        {
            return null;
        }
    }

    private static DATA_BLOB CreateDataBlob(byte[] data)
    {
        return new DATA_BLOB
        {
            cbData = (uint)data.Length,
            pbData = Marshal.AllocHGlobal((nint)data.Length)
        };
    }

    private static byte[] BytesFromDataBlob(DATA_BLOB blob)
    {
        if (blob.cbData == 0 || blob.pbData == IntPtr.Zero)
            return Array.Empty<byte>();

        var data = new byte[blob.cbData];
        Marshal.Copy(blob.pbData, data, 0, (int)blob.cbData);
        return data;
    }

    private static void LocalFree(IntPtr ptr)
    {
        if (ptr != IntPtr.Zero)
            DpApi.LocalFree(ptr);
    }

    #region Win32 APIs

    private static class DpApi
    {
        public const uint CRYPTPROTECT_UI_FORBIDDEN = 1;

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern IntPtr LocalFree(IntPtr hObject);

        [DllImport("crypt32.dll", SetLastError = true)]
        public static extern bool CryptProtectData(
            ref DATA_BLOB pDataIn,
            string? szDataDescr,
            IntPtr pOptionalEntropy,
            IntPtr pvReserved,
            IntPtr? pPromptStruct,
            uint dwFlags,
            out DATA_BLOB pDataOut);

        [DllImport("crypt32.dll", SetLastError = true)]
        public static extern bool CryptUnprotectData(
            ref DATA_BLOB pobufData,
            out IntPtr pszDataDescr,
            IntPtr pOptionalEntropy,
            IntPtr pvReserved,
            IntPtr? pPromptStruct,
            uint dwFlags,
            out DATA_BLOB pbufData);
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct DATA_BLOB
    {
        public uint cbData;
        public IntPtr pbData;
    }

    #endregion
}