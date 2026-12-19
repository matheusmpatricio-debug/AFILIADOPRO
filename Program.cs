using System;
using System.Reflection;

class Program
{
    static void Main()
    {
        try
        {
            var assembly = Assembly.LoadFrom("src/AfiliadoPro.Platform/bin/Release/net10.0/AfiliadoPro.Platform.dll");
            foreach (var t in assembly.GetTypes())
            {
                Console.WriteLine($"Type: {t.FullName}");
                foreach (var m in t.GetMembers(BindingFlags.Public | BindingFlags.Instance | BindingFlags.Static))
                {
                    Console.WriteLine($"  {m.MemberType}: {m.Name}");
                }
            }
        }
        catch (Exception ex)
        {
            Console.WriteLine($"Error: {ex.Message}");
        }
    }
}
