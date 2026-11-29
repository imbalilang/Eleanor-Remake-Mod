param([string]$Version='0.81',[string]$TextureFolder='Textures/Items',[string]$Python='python')
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$textureSource=if([IO.Path]::IsPathRooted($TextureFolder)){$TextureFolder}else{Join-Path $root $TextureFolder}
if(-not (Test-Path -LiteralPath $textureSource)){throw "Texture folder not found: $textureSource"}
[xml]$manifest=Get-Content (Join-Path $root 'manifest.xml') -Raw
if($manifest.Manifest.ModVersion -ne $Version){throw 'Release version differs from manifest.'}
$parent=Join-Path $root ('dist/workshop-'+$Version)
$stage=Join-Path $parent 'EleanorRomance'
$distRoot=[IO.Path]::GetFullPath((Join-Path $root 'dist')).TrimEnd('\')+'\'
$stageFull=[IO.Path]::GetFullPath($stage)
if(-not $stageFull.StartsWith($distRoot,[StringComparison]::OrdinalIgnoreCase)){
    throw "Refusing to clean staging path outside dist: $stageFull"
}
if(Test-Path -LiteralPath $stage){Remove-Item -LiteralPath $stage -Recurse -Force}
$null=New-Item -ItemType Directory -Path $stage -Force
foreach($file in @('manifest.xml','README.md','preview.png')){Copy-Item -LiteralPath (Join-Path $root $file) -Destination (Join-Path $stage $file) -Force}
foreach($file in @('EleanorRomance.dll','EleanorRomance.deps.json')){Copy-Item -LiteralPath (Join-Path $root ('bin/Release/'+$file)) -Destination (Join-Path $stage $file) -Force}
foreach($folder in @('Localization','Textures/Items')){
    $null=New-Item -ItemType Directory -Path (Join-Path $stage $folder) -Force
    $source=if($folder -eq 'Textures/Items'){$textureSource}else{Join-Path $root $folder}
    Get-ChildItem -LiteralPath $source -File | ForEach-Object {
        Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $stage ($folder+'/'+$_.Name)) -Force
    }
}
& $Python (Join-Path $PSScriptRoot 'pack_hd_portraits.py') (Join-Path $root 'PortraitsHD') (Join-Path $stage 'PortraitsHD') | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'HD portrait export failed.' }
$inventory=@(Get-ChildItem -LiteralPath $stage -File -Recurse | Sort-Object FullName | ForEach-Object {
    [pscustomobject]@{path=$_.FullName.Substring($stage.Length+1).Replace('\','/');length=$_.Length;sha256=(Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash}
})
$inventory | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $parent 'release-files.json') -Encoding utf8
$archive=Join-Path $root ('dist/EleanorRomance-'+$Version+'.zip')
Compress-Archive -LiteralPath $stage -DestinationPath $archive -Force
[pscustomobject]@{version=$Version;files=$inventory.Count;bytes=($inventory|Measure-Object length -Sum).Sum;folder=$stage;archive=$archive;sha256=(Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash}
