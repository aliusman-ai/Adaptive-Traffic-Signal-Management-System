# MARS 4.5

Download the executable JAR from the [official MARS 4.5 release](https://github.com/dpetersanderson/MARS/releases/tag/v.4.5.1). Under **Assets**, select the JAR and save it in this folder as `Mars4_5.jar`. Keep the extension even if Windows hides known extensions. The automatically generated source archives do not contain the simulator.

The repository excludes JARs. The tested file's SHA-256 digest is `AC340B676BA2B62246B9DF77E62F81AD4447BCFD329AB539716BCD09950B7096`. From the repository root you can compare your copy with the one tested here.

```powershell
Get-FileHash .\tools\Mars4_5.jar -Algorithm SHA256
```

MARS is developed by Pete Sanderson and Kenneth Vollmar. Its [MIT license](https://github.com/dpetersanderson/MARS/blob/main/MARSlicense.txt) requires preserving the copyright and permission notices when redistributing copies or substantial portions. The JAR contains its own `MARSlicense.txt`. The simulator's license is separate from the traffic project.
