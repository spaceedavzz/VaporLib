@echo off
rem builds VaporLib.dll with the C# compiler that comes with Windows; run it inside GameData\VaporLib\Source\Plugin
set M=..\..\..\..\KSP_x64_Data\Managed
%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe /noconfig /nologo /target:library /optimize+ /nostdlib+ /out:..\..\Plugins\VaporLib.dll /r:%M%\mscorlib.dll /r:%M%\System.dll /r:%M%\System.Core.dll /r:%M%\UnityEngine.dll /r:%M%\UnityEngine.CoreModule.dll /r:%M%\UnityEngine.ParticleSystemModule.dll /r:%M%\UnityEngine.PhysicsModule.dll /r:%M%\UnityEngine.AnimationModule.dll /r:%M%\UnityEngine.UI.dll /r:%M%\Assembly-CSharp.dll *.cs
