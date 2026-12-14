#requires -Version 7.0
# Offline checks against the supplied installed game assemblies. Game and mod DLLs are
# rewritten only in memory; no game files or saves are modified.
param(
    [Parameter(Mandatory=$true)][string]$Managed,
    [string]$ModDll = (Join-Path $PSScriptRoot '..\bin\Release\EleanorRomance.dll'),
    [switch]$Maid,
    [switch]$Dual,
    [switch]$Rewrite,
    [switch]$ReleaseQA,
    [switch]$ChapterNight,
    [switch]$SmokeOnly
)
if($ChapterNight){$ReleaseQA=$true}
if($ReleaseQA){$Rewrite=$true}
$ErrorActionPreference = 'Stop'
$script:TestPhase = 'fixture'
trap {
    $classification = if ($_.Exception.ToString() -match 'ECall|InternalCall') {
        'ENVIRONMENT_FAILURE'
    } elseif ($script:TestPhase -in @('fixture','load')) {
        'TOOL_FAILURE'
    } elseif ($_.Exception.Message -like '[[]STORY_FAILURE[]]*') {
        'STORY_FAILURE'
    } else {
        'RUNTIME_OR_FIXTURE_FAILURE'
    }
    Write-Host "[$classification] phase=$script:TestPhase location=$($_.InvocationInfo.ScriptName):$($_.InvocationInfo.ScriptLineNumber)"
    Write-Host $_.Exception.Message
    Write-Host $_.ScriptStackTrace
    break
}
Add-Type -Path (Join-Path $Managed 'Unity.Burst.Cecil.dll')
$resolve = [Func[System.Runtime.Loader.AssemblyLoadContext,System.Reflection.AssemblyName,System.Reflection.Assembly]]({
    param($context,$name)
    if ($name.Name.EndsWith('.resources')) { return $null }
    $candidate = [IO.Path]::Combine($Managed, $name.Name + '.dll')
    if ([IO.File]::Exists($candidate)) { return $context.LoadFromAssemblyPath($candidate) }
    return $null
}.GetNewClosure())
[System.Runtime.Loader.AssemblyLoadContext]::Default.add_Resolving($resolve)
$cecilResolver = [Mono.Cecil.DefaultAssemblyResolver]::new()
$cecilResolver.AddSearchDirectory($Managed)
$read = [Mono.Cecil.ReaderParameters]::new()
$read.AssemblyResolver = $cecilResolver
$game = [Mono.Cecil.AssemblyDefinition]::ReadAssembly((Join-Path $Managed 'Assembly-CSharp.dll'), $read)
$mod = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($ModDll, $read)
function GetCType($assembly, $name) { $assembly.MainModule.GetTypes() | Where-Object FullName -eq $name }
function Method($assembly, $type, $name, $count = -1) {
    $methods = (GetCType $assembly $type).Methods | Where-Object Name -eq $name
    if ($count -ge 0) { $methods = $methods | Where-Object { $_.Parameters.Count -eq $count } }
    $result = $methods | Select-Object -First 1
    if ($null -eq $result) { throw "Fixture method missing: $type.$name (parameter count $count)" }
    return $result
}
function Import-Reference($module, $reference) {
    if ($null -eq $reference) { throw 'Fixture attempted to import a null reference.' }
    if ($reference -is [Mono.Cecil.MethodReference]) {
        return $module.ImportReference([Mono.Cecil.MethodReference]$reference)
    }
    if ($reference -is [Reflection.MethodBase]) {
        return $module.ImportReference([Reflection.MethodBase]$reference)
    }
    if ($reference -is [Mono.Cecil.TypeReference]) {
        return $module.ImportReference([Mono.Cecil.TypeReference]$reference)
    }
    if ($reference -is [type]) { return $module.ImportReference([type]$reference) }
    throw "Unsupported fixture import: $($reference.GetType().FullName)"
}
function Body($method) {
    $method.Body = [Mono.Cecil.Cil.MethodBody]::new($method)
    return $method.Body.GetILProcessor()
}
function Ret($assembly, $type, $name, $count = -1) {
    $il = Body (Method $assembly $type $name $count)
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
}
# Replace only rendering, localization, stock lookup and departure UI boundaries.
# Native business-done detection, post-deal grafting, completion hooks, shape
# transforms and collision tests remain unchanged and run below.
foreach ($assembly in @($game,$mod)) {
    foreach ($type in $assembly.MainModule.GetTypes()) {
        foreach ($method in $type.Methods) {
            if (!$method.HasBody) { continue }
            foreach ($instruction in @($method.Body.Instructions)) {
                if ($instruction.OpCode.Code -in @('Call','Callvirt') -and
                    $instruction.Operand.DeclaringType.FullName -eq 'UnityEngine.Debug' -and
                    $instruction.Operand.ReturnType.FullName -eq 'System.Void') {
                    $n = $instruction.Operand.Parameters.Count
                    for ($i = 1; $i -lt $n; $i++) {
                        $method.Body.GetILProcessor().InsertBefore($instruction,
                            [Mono.Cecil.Cil.Instruction]::Create([Mono.Cecil.Cil.OpCodes]::Pop))
                    }
                    $instruction.OpCode = [Mono.Cecil.Cil.OpCodes]::Pop
                    $instruction.Operand = $null
                }
            }
        }
    }
}
$dialog = GetCType $game 'Dialogue'
$setText = $dialog.Methods | Where-Object { $_.Name -eq 'SetText' -and $_.Parameters[1].ParameterType.FullName -eq 'System.String' }
$il = Body $setText
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_0)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_1)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Stfld,($dialog.Fields | Where-Object Name -eq 'title'))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_0)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_2)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Stfld,($dialog.Fields | Where-Object Name -eq 'plainText'))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_0)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
foreach ($typeName in @('DialogUIManager','PlayerStore','StoreStation')) {
    $type = GetCType $game $typeName
    $field = [Mono.Cecil.FieldDefinition]::new('TestInstance',
        [Mono.Cecil.FieldAttributes]::Public -bor [Mono.Cecil.FieldAttributes]::Static, $type)
    $type.Fields.Add($field)
    $il = Body (Method $game $typeName 'get_Instance')
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Ldsfld,$field)
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
}
if($Maid){
    # Model the actual menu lifecycle: there is no store yet. Any access to
    # the native creating getter is a bootstrap error, including swallowed ones.
    $t=GetCType $game 'PlayerStore'
    $reads=[Mono.Cecil.FieldDefinition]::new('TestInstanceReads',[Mono.Cecil.FieldAttributes]'Public,Static',$game.MainModule.TypeSystem.Int32)
    $t.Fields.Add($reads)
    $instance=$t.Fields | Where-Object Name -eq 'TestInstance'
    $il=Body (Method $game 'PlayerStore' 'get_Instance')
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Ldsfld,$reads);$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldc_I4_1)
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Add);$il.Emit([Mono.Cecil.Cil.OpCodes]::Stsfld,$reads)
    $ready=[Mono.Cecil.Cil.Instruction]::Create([Mono.Cecil.Cil.OpCodes]::Ldsfld,$instance)
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Ldsfld,$instance);$il.Emit([Mono.Cecil.Cil.OpCodes]::Brtrue,$ready)
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Ldstr,'PlayerStore creating getter accessed before a run exists')
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Newobj,(Import-Reference $game.MainModule ([NullReferenceException].GetConstructor([type[]]@([string])))))
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Throw)
    $il.Append($ready);$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
}
$manager = GetCType $game 'DialogUIManager'
$il = Body (Method $game 'DialogUIManager' 'StartDialogue')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_0)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_1)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Stfld,($manager.Fields | Where-Object Name -eq 'currentDialog'))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_1)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldfld,($dialog.Fields | Where-Object Name -eq 'startAction'))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Dup)
$end = [Mono.Cecil.Cil.Instruction]::Create([Mono.Cecil.Cil.OpCodes]::Pop)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Brfalse_S,$end)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Callvirt,(Import-Reference $game.MainModule ([Action].GetMethod('Invoke'))))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldc_I4_1)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
$il.Append($end)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldc_I4_1)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
$storeType = GetCType $game 'PlayerStore'
$countField = [Mono.Cecil.FieldDefinition]::new('TestDismissCount',
    [Mono.Cecil.FieldAttributes]::Public -bor [Mono.Cecil.FieldAttributes]::Static,$game.MainModule.TypeSystem.Int32)
$storeType.Fields.Add($countField)
$il = Body (Method $game 'PlayerStore' 'DismissCurrentClient')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldsfld,$countField)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldc_I4_1)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Add)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Stsfld,$countField)
$instanceField = $storeType.Fields | Where-Object Name -eq 'currentClientInstance'
$getClient = Method $game 'StoreClientInstance' 'GetClientBlueprint'
$dismissField = (GetCType $game 'StoreClient').Fields | Where-Object Name -eq 'OnDismiss'
$return = [Mono.Cecil.Cil.Instruction]::Create([Mono.Cecil.Cil.OpCodes]::Ret)
$noCallback = [Mono.Cecil.Cil.Instruction]::Create([Mono.Cecil.Cil.OpCodes]::Pop)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_0)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldfld,$instanceField)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Brfalse,$return)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_0)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldfld,$instanceField)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Callvirt,$getClient)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldfld,$dismissField)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Dup)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Brfalse,$noCallback)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Callvirt,(Import-Reference $game.MainModule ([Action].GetMethod('Invoke'))))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Br,$return)
$il.Append($noCallback)
$il.Append($return)
$instanceType = GetCType $game 'StoreClientInstance'
$stockField = [Mono.Cecil.FieldDefinition]::new('TestHasStock',
    [Mono.Cecil.FieldAttributes]::Public -bor [Mono.Cecil.FieldAttributes]::Static,$game.MainModule.TypeSystem.Boolean)
$instanceType.Fields.Add($stockField)
$il = Body (Method $game 'StoreClientInstance' 'IsCurrentClientStillHaveThingToSell')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldsfld,$stockField)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
$il = Body (Method $game 'LocHelper' 'Get' 3)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_1)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
$il = Body (Method $game 'LocHelper' 'GetLocalizedOrDefault' 4)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_1)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
# Test localization uses stable keys, preserving the PLAYER sentinel.
$il = Body (Method $mod 'EleanorRomance.L' 'Get')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_0)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
foreach ($method in @('Log','LogError')) { Ret $mod 'EleanorRomance.ModEntry' $method }
$il=Body (Method $mod 'EleanorRomance.ModEntry' 'LogError')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_0)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Call,(Import-Reference $mod.MainModule ([Console].GetMethod('WriteLine',[type[]]@([string])))))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
Ret $game 'GameGridInventory' 'Validate'
Ret $game 'GameItemElement' 'Validate'
$il = Body (Method $game 'GameItem' 'SetSpriteAndShapeFromMod')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_0)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
# Fixture for the real bracelet factory.
$directory = GetCType $game 'ItemDirectory'
$itemField = [Mono.Cecil.FieldDefinition]::new('TestItem',
    [Mono.Cecil.FieldAttributes]::Public -bor [Mono.Cecil.FieldAttributes]::Static,(GetCType $game 'GameItem'))
$directory.Fields.Add($itemField)
$il = Body (Method $game 'ItemDirectory' 'CreateEmptyItem')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldsfld,$itemField)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
$m=Method $game 'StoreClient' 'OnDealAccepted'
$m.IsPrivate=$false
$m.IsPublic=$true
$m.Name='TestOnDealAccepted'
foreach ($pair in @(@('StoreClientInstance','storeClient'),@('DialogUIManager','currentDialog'),@('StoreClient','clientBudget'))) {
    $f=(GetCType $game $pair[0]).Fields | Where-Object Name -eq $pair[1]
    $f.IsPrivate=$false
    $f.IsPublic=$true
}
# In-memory run data and chapter-construction boundaries (no save file writes).
$helper=GetCType $game 'ModHelper'
$dataMethod=Method $game 'ModHelper' 'ModDataStore'
$dataField=[Mono.Cecil.FieldDefinition]::new('TestData',
    [Mono.Cecil.FieldAttributes]::Public -bor [Mono.Cecil.FieldAttributes]::Static,$dataMethod.ReturnType)
$helper.Fields.Add($dataField)
$il=Body $dataMethod
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldsfld,$dataField)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
Ret $game 'StoreClient' 'ApplyBudgetModifier'
Ret $game 'StoreClient' 'StampOwnedCounterItems'
foreach($m in (GetCType $game 'StoreClientFactionSetup').Methods | Where-Object Name -match '^Init') {
    $il=Body $m; $il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
}
foreach($n in @('Resolve','ResolveCharacter')) {
    $il=Body (Method $mod 'EleanorRomance.PortraitCompat' $n)
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_0)
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
}
if(!$Maid){Ret $mod 'EleanorRomance.StoryEngine' 'GiveSelfRefillingPerfume'}
Ret $mod 'EleanorRomance.Items' 'EnsureBraceletSprite'
Ret $mod 'EleanorRomance.Items' 'EnsureLocketSprite'
Ret $mod 'EleanorRomance.EndingPageUI' 'HideRoutePage'
Ret $mod 'EleanorRomance.PortraitCompat' 'Refresh'
Ret $mod 'EleanorRomance.PortraitCompat' 'RegisterConfig'
Ret $mod 'EleanorRomance.VersionGate' 'Refresh'
$director = GetCType $mod 'EleanorRomance.StoryDirector'
$notice = [Mono.Cecil.FieldDefinition]::new('TestNotice',
    [Mono.Cecil.FieldAttributes]'Public,Static',$mod.MainModule.TypeSystem.String)
$director.Fields.Add($notice)
$il = Body (Method $mod 'EleanorRomance.StoryDirector' 'Notify')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_0)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Stsfld,$notice)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
$il=Body (Method $game 'SpriteDict' 'GetRandomSecSpriteName')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldstr,'maleSec1');$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
# Native choice icons and reward items are created without Unity rendering.
$master=GetCType $game 'DirectoryMaster'
$factoryField=[Mono.Cecil.FieldDefinition]::new('TestFactory',
    [Mono.Cecil.FieldAttributes]::Public -bor [Mono.Cecil.FieldAttributes]::Static,
    (Import-Reference $game.MainModule ([Func[string,bool,object]])))
$master.Fields.Add($factoryField)
$il=Body (Method $game 'DirectoryMaster' 'Item' 2)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldsfld,$factoryField)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_0)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_1)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Callvirt,(Import-Reference $game.MainModule ([Func[string,bool,object]].GetMethod('Invoke'))))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Castclass,(GetCType $game 'GameItem'))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
# Apply production Harmony prefixes while retaining native scheduler/queue bodies.
# Takeover is scoped to the three native methods, never identifier filtering.
foreach ($pair in @(
    @('CheckStoryLineEleanor','Patch_CheckStoryLineEleanor'),
    @('HandleEleanorEarlyClient','Patch_HandleEleanorEarlyClient'),
    @('HandleEleanorUncleClient','Patch_HandleEleanorUncleClient'),
    @('AddClient','Patch_NativeEleanorQueue'),
    @('AddNextClient','Patch_NativeEleanorQueueNext')
)) {
    $target = Method $game 'StoreClientManager' $pair[0]
    $prefixType = GetCType $mod ('EleanorRomance.' + $pair[1])
    $prefixType.IsNotPublic = $false; $prefixType.IsPublic = $true
    $prefix = Method $mod $prefixType.FullName 'Prefix'
    $prefix.IsPrivate = $false; $prefix.IsPublic = $true
    $il = $target.Body.GetILProcessor(); $first = $target.Body.Instructions[0]
    if ($prefix.Parameters.Count -gt 0) {
        $il.InsertBefore($first,[Mono.Cecil.Cil.Instruction]::Create([Mono.Cecil.Cil.OpCodes]::Ldarg_0))
    }
    if ($prefix.Parameters.Count -gt 1) {
        $il.InsertBefore($first,[Mono.Cecil.Cil.Instruction]::Create([Mono.Cecil.Cil.OpCodes]::Ldarg_1))
    }
    $il.InsertBefore($first,[Mono.Cecil.Cil.Instruction]::Create([Mono.Cecil.Cil.OpCodes]::Call,(Import-Reference $game.MainModule $prefix)))
    $il.InsertBefore($first,[Mono.Cecil.Cil.Instruction]::Create([Mono.Cecil.Cil.OpCodes]::Brtrue,$first))
    $il.InsertBefore($first,[Mono.Cecil.Cil.Instruction]::Create([Mono.Cecil.Cil.OpCodes]::Ret))
}
# Calendar anchoring and reputation values are run fixtures, not eligibility rules.
$il=Body (Method $game 'StorylineSchedule' 'StartDay')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldc_I4,23);$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
$repType=GetCType $game 'StoreReputation'
$repField=[Mono.Cecil.FieldDefinition]::new('TestSecRep',
    [Mono.Cecil.FieldAttributes]::Public -bor [Mono.Cecil.FieldAttributes]::Static,$game.MainModule.TypeSystem.Int32)
$repType.Fields.Add($repField)
$il=Body (Method $game 'StoreReputation' 'GetSecReputation')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldsfld,$repField);$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
# Cash changes keep the actual arithmetic, omitting UI refresh and animation.
$il=Body (Method $game 'PlayerStore' 'ModCash' 2)
$cashField=$storeType.Fields|Where-Object Name -eq 'playerCash'
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_0);$il.Emit([Mono.Cecil.Cil.OpCodes]::Dup)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldfld,$cashField);$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_1)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Add);$il.Emit([Mono.Cecil.Cil.OpCodes]::Stfld,$cashField)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
$il=Body (Method $game 'DialogUIManager' 'CurrentClientLeave')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Call,(Method $game 'PlayerStore' 'get_Instance'))
foreach($i in 1..3){$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldc_I4_0)}
$il.Emit([Mono.Cecil.Cil.OpCodes]::Callvirt,(Method $game 'PlayerStore' 'DismissCurrentClient'))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
foreach($getter in @('get_frontInvinvElement','get_backInvinvElement','get_invElement','get_showcaseElement')){
    $method=Method $game 'EmporiumEntry' $getter
    $il=Body $method
    if($getter -in @('get_frontInvinvElement','get_backInvinvElement')){
        $field=[Mono.Cecil.FieldDefinition]::new(('Test'+$getter.Substring(4)),
            [Mono.Cecil.FieldAttributes]'Public,Static',$method.ReturnType)
        (GetCType $game 'EmporiumEntry').Fields.Add($field)
        $il.Emit([Mono.Cecil.Cil.OpCodes]::Ldsfld,$field)
    }else{$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldnull)}
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
}
$placementType=GetCType $game 'GraphUtils'
foreach($pair in @(@('TestRemaining',$game.MainModule.TypeSystem.Int32),@('TestLastGift',(GetCType $game 'GameItem')))){
    $placementType.Fields.Add([Mono.Cecil.FieldDefinition]::new($pair[0],
        [Mono.Cecil.FieldAttributes]::Public -bor [Mono.Cecil.FieldAttributes]::Static,$pair[1]))
}
foreach($name in @('TryAcceptAllMid','TryAcceptAll')){
    $il=Body (Method $game 'GraphUtils' $name 3)
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_1)
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Stsfld,($placementType.Fields|Where-Object Name -eq 'TestLastGift'))
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Ldsfld,($placementType.Fields|Where-Object Name -eq 'TestRemaining'))
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
}
$il=Body (Method $game 'GraphUtils' 'DestroyIfUnplaced')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldc_I4_1);$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
# The placement fixture only needs a non-null Emporium singleton.
$entry=GetCType $game 'EmporiumEntry'
$entryField=[Mono.Cecil.FieldDefinition]::new('TestInstance',
    [Mono.Cecil.FieldAttributes]::Public -bor [Mono.Cecil.FieldAttributes]::Static,$entry)
$entry.Fields.Add($entryField)
$il=Body (Method $game 'EmporiumEntry' 'get_Instance')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldsfld,$entryField);$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
if($Maid){
    . (Join-Path $PSScriptRoot 'test_maid_boundaries.ps1')
    . (Join-Path $PSScriptRoot 'test_business_boundaries.ps1')
    . (Join-Path $PSScriptRoot 'test_scav_boundaries.ps1')
}
if($Dual){. (Join-Path $PSScriptRoot 'test_dual_boundaries.ps1')}
. (Join-Path $PSScriptRoot 'test_speaker_boundaries.ps1')
if($Rewrite){
    $il=Body (Method $mod 'EleanorRomance.ModEntry' 'LogError')
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_0)
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Call,(Import-Reference $mod.MainModule ([Console].GetMethod('WriteLine',[type[]]@([string])))))
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
    $inventoryGetter = Method $game 'EmporiumEntry' 'get_invElement'
    $fixtureInventory = [Mono.Cecil.FieldDefinition]::new('TestRewriteInventory',
        [Mono.Cecil.FieldAttributes]'Public,Static',$inventoryGetter.ReturnType)
    (GetCType $game 'EmporiumEntry').Fields.Add($fixtureInventory)
    $il=Body $inventoryGetter
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Ldsfld,$fixtureInventory)
    $il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
    $method = Method $mod 'EleanorRomance.StoryPresentation' 'MarkCompanion'
    $method.IsAssembly=$false
    $method.IsPublic=$true
    if (!$Maid) { Ret $game 'GameItemElement' 'Destroy' }
}
if($ReleaseQA){. (Join-Path $PSScriptRoot 'test_release_qa_boundaries.ps1')}
if($ChapterNight){. (Join-Path $PSScriptRoot 'test_cg_night_boundaries.ps1')}
$script:TestPhase = 'load'
foreach ($assembly in @($game,$mod)) {
    $stream = [IO.MemoryStream]::new()
    $assembly.Write($stream)
    $stream.Position = 0
    $null = [System.Runtime.Loader.AssemblyLoadContext]::Default.LoadFromStream($stream)
    $stream.Dispose()
}
function Assert($condition,$message) {
    if (!$condition) { throw "[STORY_FAILURE] $message" }
}
function Blank($type) { [System.Runtime.CompilerServices.RuntimeHelpers]::GetUninitializedObject($type) }
if ($SmokeOnly) {
    if ($null -eq [EleanorRomance.VanillaEleanorBridge].GetMethod('PrepareScheduledClient')) {
        throw 'Current bridge API unavailable after fixture load.'
    }
    'PASS: fixture imports and patched game/mod assembly loading.'
    return
}
$script:TestPhase = 'scenarios'
if($Maid){
    [PlayerStore]::TestInstance=$null
    $reproduced=$false
    try{[EleanorRomance.MaidProjects]::Register()}catch{$reproduced=$true}
    Assert ($reproduced -and [PlayerStore]::TestInstanceReads -gt 0) 'Bootstrap fixture did not reproduce the unsafe native registration path.'
    [EleanorRomance.MaidProjects]::Unregister()
    [PlayerStore]::TestInstanceReads=0
    $entry=[EleanorRomance.ModEntry]::new()
    $entry.OnEnable();$entry.OnEnable()
    Assert (@([AfterhourEvents]::GetAll() | Where-Object id -eq 'er_eleanor_scav_assistance').Count -eq 1) 'Repeated menu enable duplicated the landfill event.'
    Assert ([PlayerStore]::TestInstanceReads -eq 0) 'Enabling in the mod menu touched/created PlayerStore.'
    $initHook=([ModHook]).GetField('OnGameLoadedInit',[Reflection.BindingFlags]'Public,NonPublic,Static').GetValue($null)
    $registration=@($initHook.GetInvocationList() | Where-Object {$_.Method.DeclaringType.FullName -eq 'EleanorRomance.MaidProjects' -and $_.Method.Name -eq 'Register'})
    Assert ($registration.Count -eq 1) 'Enable repeated or omitted the deferred registration hook.'
    $entry.OnDisable()
    Assert ($null -eq [AfterhourEvents]::GetDefinition('er_eleanor_scav_assistance')) 'Disable retained the landfill event definition.'
    Assert ([PlayerStore]::TestInstanceReads -eq 0) 'Disabling in the mod menu touched/created PlayerStore.'
    $initHook=([ModHook]).GetField('OnGameLoadedInit',[Reflection.BindingFlags]'Public,NonPublic,Static').GetValue($null)
    Assert ($null -eq $initHook -or @($initHook.GetInvocationList() | Where-Object {$_.Method.DeclaringType.FullName -eq 'EleanorRomance.MaidProjects'}).Count -eq 0) 'Disable retained the registration hook.'
    'PASS: menu enable/disable without PlayerStore, original failure reproduced, and deferred hook deduplication.'
}
$store = Blank ([PlayerStore])
[PlayerStore]::TestInstance = $store
$store.startingPerks = [System.Collections.Generic.List[StartingPerk]]::new()
$store.storeReputations = [System.Collections.Generic.List[StoreReputation]]::new()
$ui = Blank ([DialogUIManager])
[DialogUIManager]::TestInstance = $ui
$script:builds=0
$script:commits=0
function New-Trade($intent) {
    $script:builds=0; $script:commits=0
    [PlayerStore]::TestDismissCount = 0
    $client = [StoreClient]::new()
    $client.clientFaction = 'FACTION_UPPER_LEVEL'
    $client.clientIntent = $intent
    $client.acceptDealDialogue = [Dialogue]::new().SetText('Eleanor','Agreed.')
    $instance = Blank ([StoreClientInstance])
    $instance.storeClient = $client
    $store.currentClientInstance = $instance
    [EleanorRomance.StoryEngine]::InterceptDismiss($client,
        [Func[Dialogue]]{
            $script:builds++
            return [Dialogue]::new().SetText('Eleanor','Wrap-up.').SetNextDialogue(
                [Dialogue]::new().SetText('PLAYER','Goodbye.'))
        },
        [Action]{ $script:commits++ })
    $client.CompleteClientCreation($true)
    return $client
}
function Finish-Dialogue($head) {
    $node = $head
    while ($node) {
        if ($node.startAction) { $node.startAction.Invoke() }
        $node.ExecuteEndAction()
        $node = $node.nextDialogue
    }
}
function Finish-Dialogue-WithChoices($head) {
    $node = $head
    $guard = 0
    while ($node -and $guard -lt 200) {
        $guard++
        if ($node.startAction) { $node.startAction.Invoke() }
        $node.ExecuteEndAction()
        if ($node.choices.Count -gt 0) {
            $choice = $node.choices[0]
            if ($choice.Item3) { $choice.Item3.Invoke() }
            $node = $choice.Item2
            continue
        }
        $node = $node.nextDialogue
    }
}
# Native accept callback adds a continuation while stock remains, then the same
# callback selects the chapter's dynamic allDone chain after the last purchase.
$c = New-Trade ([StoreClient+ClientIntent]::SELL)
[StoreClientInstance]::TestHasStock=$true
$null=$ui.StartDialogue($c.acceptDealDialogue,$false)
Assert ($script:builds -eq 0 -and !$c.isBusinessComplete -and !$c.allDoneDialogue) 'Partial trade ended the visit.'
Assert ($c.acceptDealDialogue.nextDialogue -ne $null) 'Native continuation is missing.'
[StoreClientInstance]::TestHasStock=$false
$c.TestOnDealAccepted($null)
Assert ($script:builds -eq 1 -and $c.isBusinessComplete -and !$c.dismissable) 'Last item did not start wrap-up.'
Finish-Dialogue $ui.currentDialog
Assert ($script:commits -eq 1 -and [PlayerStore]::TestDismissCount -eq 1) 'Last-item wrap-up did not commit/dismiss exactly once.'
# Wholesale path starts accept again with its previous graft still attached.
$c = New-Trade ([StoreClient+ClientIntent]::SELL)
[StoreClientInstance]::TestHasStock=$true
$null=$ui.StartDialogue($c.acceptDealDialogue,$false)
[StoreClientInstance]::TestHasStock=$false
$c.CompleteBusiness()
$null=$ui.StartDialogue($c.acceptDealDialogue,$false)
Assert ($c.acceptDealDialogue.nextDialogue -eq $c.allDoneDialogue) 'Wholesale did not replace the earlier continuation.'
Finish-Dialogue $c.acceptDealDialogue
Assert ($script:builds -eq 1 -and $script:commits -eq 1) 'Wholesale completion duplicated or skipped.'
# First deal can itself be the final deal.
$c = New-Trade ([StoreClient+ClientIntent]::SELL)
[StoreClientInstance]::TestHasStock=$false
$null=$ui.StartDialogue($c.acceptDealDialogue,$false)
Finish-Dialogue $c.acceptDealDialogue
Assert ($script:builds -eq 1 -and $script:commits -eq 1) 'First/final deal did not complete.'
# Native buyer budget detection: keep trading at 1, finish at 0.
$c = New-Trade ([StoreClient+ClientIntent]::BUY)
$c.useClientBudget=$true
$c.clientBudget=1
$c.TestOnDealAccepted($null)
Assert ($script:builds -eq 0) 'Buyer with money was dismissed.'
$c.clientBudget=0
$c.TestOnDealAccepted($null)
Finish-Dialogue $ui.currentDialog
Assert ($script:commits -eq 1) 'Exhausted buyer budget did not complete.'
# Manual next-customer path uses the identical wrap-up with no transaction.
$c = New-Trade ([StoreClient+ClientIntent]::SELL)
$store.TryPlayerDismissCurrentClient($true)
Finish-Dialogue $ui.currentDialog
Assert ($script:builds -eq 1 -and $script:commits -eq 1) 'Manual completion failed.'
$tail=[EleanorRomance.StoryEngine]::Tail($ui.currentDialog)
$tail.ExecuteEndAction()
Assert ($script:commits -eq 1) 'Completion was committed twice.'
'PASS: native partial/last-item/wholesale/first-final/budget/manual trade paths.'

function New-Item($mask,$width=4,$x=0,$y=0,$flip=$false,$rotation=0) {
    $item = Blank ([GameItemElement])
    $item.identifier='eleanor_romance.upper_bracelet'
    $item.state=[TagSystem]::new()
    $item.modifiedState=[TagSystem]::new()
    $item.itemFeatures=[System.Collections.Generic.List[ItemFeature]]::new()
    $item.itemTypes=[System.Collections.Generic.List[string]]::new()
    $item.unitCount=1
    $item.shape=[GridShapeBuilder]::new().SetData($mask,$width).Build()
    $item.modifiedShape=[GridShapeBuilder]::new($item.shape).SetTransform($x,$y,$flip,$rotation).Build()
    $item.mayInventoryAddItemFunc=[Func[GameItem,GameInventory,bool]]{param($i,$inv) $true}
    return $item
}
[DirectoryMaster]::TestFactory=[Func[string,bool,object]]{
    param($identifier,$owned)
    $item=New-Item '1' 1
    $item.identifier=$identifier
    $item.unitValue=100
    if($identifier -eq 'luxury_supply_crate'){
        $item.unitValue=300
        [StolenHelper]::InitStolenItem($item,100)
    }
    if($identifier -eq 'portable_water_purifier') { [DurabilityHelper]::InitItemWithDurability($item,250) }
    if($identifier -eq 'pheromone_perfume') { [UseCountHelper]::InitUseCountItem($item,5,$false,$false,$false,0,0) }
    if($owned){ [GeneralHelper]::SetItemOwned($item,$true) }
    return $item
}
[EmporiumEntry]::TestInstance=Blank ([EmporiumEntry])
if($Rewrite){
    # Unity's null operator treats an uninitialized MonoBehaviour as destroyed.
    # Give the inventory-host fixture a live handle without invoking Unity.
    [UnityEngine.Object].GetField('m_CachedPtr',[Reflection.BindingFlags]'NonPublic,Instance').SetValue(
        [EmporiumEntry]::TestInstance,[IntPtr]1)
}
function Count-Cells($shape) {
    $n=0
    for($y=0;$y -lt $shape.height;$y++){for($x=0;$x -lt $shape.width;$x++){if($shape.GetLocal($x,$y)){$n++}}}
    return $n
}
function New-Inventory {
    $inv=Blank ([GameGridInventory])
    [GameGridInventory].GetField('<inventoryShape>k__BackingField',[Reflection.BindingFlags]'NonPublic,Instance').SetValue(
        $inv,[GridShapeBuilder]::new().SetData(('0'*64),8).SetDataOutside([byte]1).Build())
    $inv.mayInventoryAddItemFunc=[Func[GameItem,GameInventory,bool]]{param($i,$v) $true}
    [GameGridInventory].GetField('items',[Reflection.BindingFlags]'NonPublic,Instance').SetValue(
        $inv,[System.Collections.Generic.List[GameItem]]::new())
    return $inv
}
function Inventory-Items($inv) {
    # Native childItems returns a copy; populate the underlying fixture list.
    return ,([GameGridInventory].GetField('items',[Reflection.BindingFlags]'NonPublic,Instance').GetValue($inv))
}
[ItemDirectory]::TestItem=New-Item '1' 1
$created=[EleanorRomance.Items]::CreateBracelet()
Assert ($created.shape.width -eq 2 -and $created.shape.height -eq 1 -and
    $created.spritePath -eq 'eleanor_bracelet_compact') 'Bracelet factory has the wrong shape or sprite.'
'PASS: compact 2x1 bracelet factory.'
# Native small positive markups must count as generosity, not just >25%.
foreach($paid in @(101,110,120,125,130)){
    $item=New-Item '1' 1
    $item.unitValue=100
    $tracker=[EleanorRomance.StoryEngine+DealTracker]::new()
    # Native base pricing runs on a simple 100-credit fixture without price features.
    $tracker.Record($item,$paid,$true)
    Assert ($tracker.Dominant -eq 'D') "Markup $paid was not generous."
}
'PASS: small and large overpayment classifications.'
# Lowball must come from the native bargain action, not from the settled price
# ratio.  Wholesale and other non-bargained low prices must stay fair.
$item=New-Item '1' 1;$item.unitValue=100
$tracker=[EleanorRomance.StoryEngine+DealTracker]::new()
$tracker.Record($item,70,$true)
Assert (!$tracker.Lowball -and $tracker.Dominant -eq 'F') 'A non-bargained low settled price was classified as a lowball.'
$tracker=[EleanorRomance.StoryEngine+DealTracker]::new()
$tracker.Record($item,50,$true)
Assert (!$tracker.Lowball -and $tracker.Dominant -eq 'F') 'A deep non-bargained low price was classified as a lowball.'
'PASS: non-bargained low prices stay fair; lowball is action-based.'

# All trading chapter factories use the same native automatic completion
# flow as well as the optional manual finish; assert real persisted progression.
[ModHelper]::TestData=[System.Collections.Generic.Dictionary[string,string]]::new()
$station=Blank ([StoreStation]);$station.dayCounter=40
[StoreStation]::TestInstance=$station
$next=@{1=2;2=3;3=4;6=7;7=8;10=11;18=19;19=20;22=23}
foreach($manual in @($false,$true)){
    foreach($chapter in ($next.Keys | Sort-Object)){
        [EleanorRomance.RomanceState]::ResetForNewGame($false)
        [PlayerStore]::TestDismissCount=0
        [EleanorRomance.RomanceState]::Chapter=$chapter-1
        [EleanorRomance.RomanceState]::PendingChapter=$chapter
        [EleanorRomance.RomanceState]::MotherState=1
        $c=[EleanorRomance.EleanorStory]::CreateClient($chapter)
        Assert ($c -ne $null -and $c.isBargainAvailable) "Chapter $chapter has no bargaining."
        $expectedAccept = if ($chapter -eq 3) { 'er_ch3_trade_accept' } else { 'er_line_trade_accept' }
        Assert ($c.acceptDealDialogue.plainText -eq $expectedAccept) "Chapter $chapter has a placeholder acceptance."
        $instance=Blank ([StoreClientInstance]);$instance.storeClient=$c
        $store.currentClientInstance=$instance
        $ui.currentDialog=$null
        if($manual) {
            $store.TryPlayerDismissCurrentClient($true)
        } else {
            if($c.clientIntent -eq [StoreClient+ClientIntent]::SELL) {
                $item=New-Item '1' 1;$item.unitValue=100
                if($c.onItemSold){$c.onItemSold.Invoke($item,110)}
                [StoreClientInstance]::TestHasStock=$false
            } else {
                $c.clientBudget=0
            }
            $c.TestOnDealAccepted($null)
        }
        Finish-Dialogue-WithChoices $ui.currentDialog
        $expected = if ($chapter -eq 10 -and $manual) {12} else {$next[$chapter]}
        Assert ([EleanorRomance.RomanceState]::Chapter -eq $expected -and
            [EleanorRomance.RomanceState]::PendingChapter -eq 0 -and
            [PlayerStore]::TestDismissCount -eq 1) "Chapter $chapter progression failed (manual=$manual)."
        if(!$manual -and $chapter -in @(3,7,19)) {
            Assert ([EleanorRomance.RomanceState]::Affection -eq 2 -and
                [EleanorRomance.RomanceState]::Discounts -eq 1) "Chapter $chapter did not reward overpayment."
        }
        if($chapter -eq 18) {
            Assert ([EleanorRomance.RomanceState]::MotherVisited) 'Mother left without committing her visit.'
        }
    }
}
'PASS: common trade chapters x automatic/manual completion, bargaining and actual affection/progression state.'

function Reset-Run($chapter=5) {
    [EleanorRomance.RomanceState]::ResetForNewGame($false)
    [EleanorRomance.RomanceState]::Chapter=$chapter
    [EleanorRomance.RomanceState]::PendingChapter=$chapter
    $store.storeClientData=[StoreClientData]::new()
    $store.storeClientManager=[StoreClientManager]::new()
    $store.networkUpgrade=[System.Collections.Generic.Dictionary[string,NetworkUpgrade]]::new()
    $store.currentClientInstance=$null
    [PlayerStore]::TestDismissCount=0
    $station.dayCounter=40
    [GraphUtils]::TestRemaining=0
    [StoreReputation]::TestSecRep=0
}
function Use-Client($client) {
    $instance=Blank ([StoreClientInstance]);$instance.storeClient=$client
    $store.currentClientInstance=$instance
}
function Choice-Node($head) {
    while($head -and $head.choices.Count -eq 0){$head=$head.nextDialogue}
    return $head
}

function Assert-PausedSave($notice) {
    $snapshot = [System.Collections.Generic.Dictionary[string,string]]::new([ModHelper]::TestData)
    [EleanorRomance.StoryDirector]::TestNotice = $null
    [EleanorRomance.StoryDirector]::OnGameLoadedEarly()
    [EleanorRomance.StoryDirector]::OnGenerateCustomerVeryEarly($store.storeClientManager)
    Assert ([EleanorRomance.StoryDirector]::TestNotice -eq $notice) 'Unexpected save support notice.'
    Assert (![EleanorRomance.RomanceState]::StoryActive -and [EleanorRomance.StoryDirector]::ShouldSuppressOriginal -and
        $store.storeClientManager.clientStack.Count -eq 0 -and
        [EleanorRomance.StoryDirector]::PendingChapterForDay($station.dayCounter) -eq 0) 'An unsupported save queued story progression.'
    Assert ($snapshot.Count -eq [ModHelper]::TestData.Count) 'Loading a paused save changed its stored fields.'
    foreach ($key in $snapshot.Keys) {
        Assert ([ModHelper]::TestData.ContainsKey($key) -and [ModHelper]::TestData[$key] -ceq $snapshot[$key]) "Loading a paused save changed $key."
    }
}

Reset-Run
[ModHelper]::TestData.Clear()
$fixture = Get-Content (Join-Path $PSScriptRoot 'fixtures/legacy_800_real_anonymized.json') -Raw | ConvertFrom-Json
foreach ($field in $fixture.state.PSObject.Properties) {
    [ModHelper]::SetModData('eleanor_romance',$field.Name,[string]$field.Value)
}
[EleanorRomance.StoryDirector]::OnGameLoadedEarly()
Assert ([EleanorRomance.RomanceState]::StoryActive -and [EleanorRomance.RomanceState]::Chapter -eq 13 -and [EleanorRomance.RomanceState]::Savings -eq 800) 'The released 800-savings save lost its chapter or savings.'

Reset-Run 13
[EleanorRomance.MaidState]::FeatureVersion = 1
[EleanorRomance.StoryDirector]::OnGameLoadedEarly()
Assert ([EleanorRomance.RomanceState]::StoryActive -and [EleanorRomance.MaidState]::FeatureVersion -eq [EleanorRomance.MaidState]::V2Version -and [EleanorRomance.RomanceState]::Chapter -eq 13) 'Attendant migration lost chapter 13.'

Reset-Run 20
[EleanorRomance.DualState]::Accept()
[EleanorRomance.DualState]::Complete('d02')
[EleanorRomance.StoryDirector]::OnGameLoadedEarly()
Assert ([EleanorRomance.RomanceState]::StoryActive -and [EleanorRomance.DualState]::Done('d02') -and [EleanorRomance.RomanceState]::Chapter -eq 20) 'Dual migration erased the historical scene or the current chapter.'

Reset-Run 106
[EleanorRomance.RomanceState]::RevVersion = 1
[EleanorRomance.StoryDirector]::OnGameLoadedEarly()
Assert ([EleanorRomance.RomanceState]::StoryActive -and [EleanorRomance.RomanceState]::Chapter -eq 106) 'Historical chapter 106 failed to resume.'

Reset-Run
[EleanorRomance.RomanceState]::SchemaVersion = 3
Assert-PausedSave 'er_notice_save_schema'

Reset-Run 13
[EleanorRomance.StoryDirector]::OnGameLoadedEarly()
Assert ([EleanorRomance.RomanceState]::StoryActive -and [EleanorRomance.RomanceState]::Chapter -eq 13 -and
    [EleanorRomance.StoryDirector]::PendingChapterForDay(40) -eq 13) 'Post-rewrite common-line save failed to resume.'

Reset-Run
[ModHelper]::TestData.Clear()
Assert (![EleanorRomance.StoryDirector]::ShouldSuppressOriginal) 'Uninitialized vanilla story was suppressed.'
[EleanorRomance.RomanceState]::ResetForNewGame($true)
Assert ([EleanorRomance.RomanceState]::StoryActive -and [EleanorRomance.MaidState]::FeatureVersion -eq 2 -and
    [EleanorRomance.RomanceState]::NextVisitDay -eq 2) 'New early-start run used the wrong story format or opening date.'
'PASS: pre-rewrite saves pause without writeback, current saves resume, and the fresh run uses the current format.'

# Trial 2 pilot: live native BargainUIManager reactions on ch3 (er_story_ch3) + non-interference on ordinary NPCs.
Reset-Run 3
$ch3Client = [EleanorRomance.EleanorStory]::CreateClient(3)
Assert ($ch3Client.acceptDealDialogue.plainText -ceq 'er_ch3_trade_accept') 'ch3 acceptDealDialogue did not use custom line.'
$modAsm = [EleanorRomance.RomanceState].Assembly
$pilotType = $modAsm.GetType('EleanorRomance.EleanorBargainPilot')
$pilotEnabledField = $pilotType.GetField('Enabled',[Reflection.BindingFlags]'Static,NonPublic')
$bargainUi = Blank ([BargainUIManager])
$trackedField = [BargainUIManager].GetField('trackedClient',[Reflection.BindingFlags]'Instance,NonPublic,Public')
$trackedField.SetValue($bargainUi, $ch3Client)
$pilotEnabledField.SetValue($null, $false)
$dDisabled = [Dialogue]::new().SetText('Eleanor','vanilla_disabled')
$modAsm.GetType('EleanorRomance.BargainPilotGratefulPatch').GetMethod('Postfix',[Reflection.BindingFlags]'Static,NonPublic').Invoke($null,@($bargainUi,10,$dDisabled))
Assert ($dDisabled.plainText -ceq 'vanilla_disabled') 'Disabled EleanorBargainPilot still overrode dialogue.'
$pilotEnabledField.SetValue($null, $true)
$dGratefulLo = [Dialogue]::new().SetText('Eleanor','vanilla')
$modAsm.GetType('EleanorRomance.BargainPilotGratefulPatch').GetMethod('Postfix',[Reflection.BindingFlags]'Static,NonPublic').Invoke($null,@($bargainUi,10,$dGratefulLo))
Assert ($dGratefulLo.plainText -ceq 'er_ch3_bargain_markup_low') 'ch3 +10% markup did not override dialogue.'
$dGratefulHi = [Dialogue]::new().SetText('Eleanor','vanilla')
$modAsm.GetType('EleanorRomance.BargainPilotGratefulPatch').GetMethod('Postfix',[Reflection.BindingFlags]'Static,NonPublic').Invoke($null,@($bargainUi,20,$dGratefulHi))
Assert ($dGratefulHi.plainText -ceq 'er_ch3_bargain_markup_high') 'ch3 +20% markup did not override dialogue.'
$dReluctLo = [Dialogue]::new().SetText('Eleanor','vanilla')
$modAsm.GetType('EleanorRomance.BargainPilotReluctantPatch').GetMethod('Postfix',[Reflection.BindingFlags]'Static,NonPublic').Invoke($null,@($bargainUi,10,$dReluctLo))
Assert ($dReluctLo.plainText -ceq 'er_ch3_bargain_lowball_low') 'ch3 -10% lowball did not override dialogue.'
$dReluctHi = [Dialogue]::new().SetText('Eleanor','vanilla')
$modAsm.GetType('EleanorRomance.BargainPilotReluctantPatch').GetMethod('Postfix',[Reflection.BindingFlags]'Static,NonPublic').Invoke($null,@($bargainUi,20,$dReluctHi))
Assert ($dReluctHi.plainText -ceq 'er_ch3_bargain_lowball_high') 'ch3 -20% lowball did not override dialogue.'
$dReject = [Dialogue]::new().SetText('Eleanor','vanilla')
$modAsm.GetType('EleanorRomance.BargainPilotRejectPatch').GetMethod('Postfix',[Reflection.BindingFlags]'Static,NonPublic').Invoke($null,@($bargainUi,$dReject))
Assert ($dReject.plainText -ceq 'er_ch3_bargain_reject') 'ch3 reject did not override dialogue.'
$dLeave = [Dialogue]::new().SetText('Eleanor','vanilla')
$modAsm.GetType('EleanorRomance.BargainPilotLeavePatch').GetMethod('Postfix',[Reflection.BindingFlags]'Static,NonPublic').Invoke($null,@($bargainUi,$dLeave))
Assert ($dLeave.plainText -ceq 'er_ch3_bargain_leave') 'ch3 leave did not override dialogue.'
$dBlackmail = [Dialogue]::new().SetText('Eleanor','vanilla')
$modAsm.GetType('EleanorRomance.BargainPilotBlackmailPatch').GetMethod('Postfix',[Reflection.BindingFlags]'Static,NonPublic').Invoke($null,@($bargainUi,$dBlackmail))
Assert ($dBlackmail.plainText -ceq 'er_ch3_bargain_blackmail') 'ch3 blackmail did not override dialogue.'
$dThreaten = [Dialogue]::new().SetText('Eleanor','vanilla')
$modAsm.GetType('EleanorRomance.BargainPilotThreatenPatch').GetMethod('Postfix',[Reflection.BindingFlags]'Static,NonPublic').Invoke($null,@($bargainUi,$dThreaten))
Assert ($dThreaten.plainText -ceq 'er_ch3_bargain_threaten') 'ch3 threaten did not override dialogue.'
$tagOut = @($dReluctHi,$null,$null)
$hasExpr = [EleanorRomance.PortraitExpression].GetMethod('TryGetTag',[Reflection.BindingFlags]'Static,NonPublic').Invoke($null,$tagOut)
Assert ($hasExpr -and $tagOut[1] -ceq 'angry') 'ch3 -20% lowball did not attach angry expression tag.'
$otherNpc = [StoreClient]::new(); $otherNpc.identifier = 'vanilla_random_npc'
$trackedField.SetValue($bargainUi, $otherNpc)
$dOther = [Dialogue]::new().SetText('NPC','vanilla_keep')
$modAsm.GetType('EleanorRomance.BargainPilotReluctantPatch').GetMethod('Postfix',[Reflection.BindingFlags]'Static,NonPublic').Invoke($null,@($bargainUi,20,$dOther))
Assert ($dOther.plainText -ceq 'vanilla_keep') 'BargainPilot leaked onto a non-ch3 NPC.'

# Full 6-pool rollout coverage: common/romance/maid/rev/lydia/sophia (including er_story_mother), BUY & SELL polarity,
# plus non-interference on non-romance mod NPCs (uncle, thug, broker, shopkeeper customer).
$gPatch = $modAsm.GetType('EleanorRomance.BargainPilotGratefulPatch').GetMethod('Postfix',[Reflection.BindingFlags]'Static,NonPublic')
$rPatch = $modAsm.GetType('EleanorRomance.BargainPilotReluctantPatch').GetMethod('Postfix',[Reflection.BindingFlags]'Static,NonPublic')
$jPatch = $modAsm.GetType('EleanorRomance.BargainPilotRejectPatch').GetMethod('Postfix',[Reflection.BindingFlags]'Static,NonPublic')
$lPatch = $modAsm.GetType('EleanorRomance.BargainPilotLeavePatch').GetMethod('Postfix',[Reflection.BindingFlags]'Static,NonPublic')
$bPatch = $modAsm.GetType('EleanorRomance.BargainPilotBlackmailPatch').GetMethod('Postfix',[Reflection.BindingFlags]'Static,NonPublic')
$tPatch = $modAsm.GetType('EleanorRomance.BargainPilotThreatenPatch').GetMethod('Postfix',[Reflection.BindingFlags]'Static,NonPublic')
$poolCases = @(
    @{ id='er_story_ch7'; name=[EleanorRomance.L]::Eleanor; pool='common'; expr=$true },
    @{ id='er_story_love_1'; name=[EleanorRomance.L]::Eleanor; pool='romance'; expr=$true },
    @{ id='er_story_dual_dv06'; name=[EleanorRomance.L]::Eleanor; pool='romance'; expr=$true },
    @{ id='er_story_v2_v2_a2c1'; name=[EleanorRomance.L]::Eleanor; pool='maid'; expr=$true },
    @{ id='er_story_revv2_v2_r2c1'; name=[EleanorRomance.L]::Eleanor; pool='rev'; expr=$true },
    @{ id='er_story_dual_dv03'; name='er_name_lydia'; pool='lydia'; expr=$false },
    @{ id='er_story_love_2'; name='er_name_sophia'; pool='sophia'; expr=$false },
    @{ id='er_story_mother'; name='er_name_mother'; pool='sophia'; expr=$false }
)
foreach ($pc in $poolCases) {
    foreach ($intent in @([StoreClient+ClientIntent]::SELL, [StoreClient+ClientIntent]::BUY)) {
        $c = [StoreClient]::new()
        $c.identifier = $pc.id
        $c.displayName = $pc.name
        $c.clientIntent = $intent
        $trackedField.SetValue($bargainUi, $c)
        $isSell = ($intent -eq [StoreClient+ClientIntent]::SELL)
        $gLo = [Dialogue]::new().SetText($pc.name,'v'); $gPatch.Invoke($null,@($bargainUi,10,$gLo))
        $gHi = [Dialogue]::new().SetText($pc.name,'v'); $gPatch.Invoke($null,@($bargainUi,20,$gHi))
        $rLo = [Dialogue]::new().SetText($pc.name,'v'); $rPatch.Invoke($null,@($bargainUi,10,$rLo))
        $rHi = [Dialogue]::new().SetText($pc.name,'v'); $rPatch.Invoke($null,@($bargainUi,20,$rHi))
        $rej = [Dialogue]::new().SetText($pc.name,'v'); $jPatch.Invoke($null,@($bargainUi,$rej))
        $lv  = [Dialogue]::new().SetText($pc.name,'v'); $lPatch.Invoke($null,@($bargainUi,$lv))
        $bm  = [Dialogue]::new().SetText($pc.name,'v'); $bPatch.Invoke($null,@($bargainUi,$bm))
        $th  = [Dialogue]::new().SetText($pc.name,'v'); $tPatch.Invoke($null,@($bargainUi,$th))
        $p = $pc.pool
        Assert ($gLo.plainText -ceq "er_bargain_${p}_$(if($isSell){'sell_up_lo'}else{'buy_dn_lo'})") "$($pc.id) $intent gLo mismatch: $($gLo.plainText)"
        Assert ($gHi.plainText -ceq "er_bargain_${p}_$(if($isSell){'sell_up_hi'}else{'buy_dn_hi'})") "$($pc.id) $intent gHi mismatch: $($gHi.plainText)"
        Assert ($rLo.plainText -ceq "er_bargain_${p}_$(if($isSell){'sell_dn_lo'}else{'buy_up_lo'})") "$($pc.id) $intent rLo mismatch: $($rLo.plainText)"
        Assert ($rHi.plainText -ceq "er_bargain_${p}_$(if($isSell){'sell_dn_hi'}else{'buy_up_hi'})") "$($pc.id) $intent rHi mismatch: $($rHi.plainText)"
        Assert ($rej.plainText -ceq "er_bargain_${p}_reject") "$($pc.id) reject mismatch"
        Assert ($lv.plainText  -ceq "er_bargain_${p}_leave") "$($pc.id) leave mismatch"
        Assert ($bm.plainText  -ceq "er_bargain_${p}_blackmail") "$($pc.id) blackmail mismatch"
        Assert ($th.plainText  -ceq "er_bargain_${p}_threaten") "$($pc.id) threaten mismatch"
        $tagCheck = @($rHi,$null,$null)
        $gotExpr = [EleanorRomance.PortraitExpression].GetMethod('TryGetTag',[Reflection.BindingFlags]'Static,NonPublic').Invoke($null,$tagCheck)
        Assert ($gotExpr -eq $pc.expr) "$($pc.id) expr attach mismatch ($gotExpr vs $($pc.expr))"
    }
}
foreach ($skipNpc in @(
    @{ id='er_story_ch4'; name='er_name_uncle' },
    @{ id='er_story_threat'; name='er_name_thug' },
    @{ id='er_story_d0_broker'; name='er_name_broker' },
    @{ id='er_story_cg_maid_trade_shopkeeper'; name='er_name_customer' }
)) {
    $sc = [StoreClient]::new(); $sc.identifier = $skipNpc.id; $sc.displayName = $skipNpc.name; $sc.clientIntent = [StoreClient+ClientIntent]::BUY
    $trackedField.SetValue($bargainUi, $sc)
    $dk = [Dialogue]::new().SetText($skipNpc.name,'vanilla_keep')
    $gPatch.Invoke($null,@($bargainUi,20,$dk))
    $rPatch.Invoke($null,@($bargainUi,20,$dk))
    $jPatch.Invoke($null,@($bargainUi,$dk))
    Assert ($dk.plainText -ceq 'vanilla_keep') "BargainPilot leaked onto non-romance mod NPC $($skipNpc.id)."
}
'PASS: all 7 live BargainUIManager pools (ch3 + 6 BUY/SELL pools incl. er_story_mother) + non-interference on ordinary and non-romance mod NPCs.'

# Native aid action supplies its price, affordability predicate and accounting.
Reset-Run 6
$store.playerCash=49
$c=[EleanorRomance.EleanorStory]::CreateClient(6)
Use-Client $c
$opening=Choice-Node $c.mainDialogue
$choices=Choice-Node $opening.choices[0].Item2
Assert ($choices -and !$choices.IsChoiceEnabledAt(0)) 'Cash aid should exist but be disabled below 50.'
$store.playerCash=50
Assert ($choices.IsChoiceEnabledAt(0)) 'Cash aid did not unlock after taking out cash.'
$cash=$choices.choices[0]
$cash.Item3.Invoke()
Assert ($store.playerCash -eq 0 -and $store.storeClientData.eleanorHelpedTimes -eq 1 -and
    [EleanorRomance.RomanceState]::HardshipCashGiven) 'Native 50-credit aid did not pay/record exactly once.'
$cash.Item3.Invoke()
Assert ($store.playerCash -eq 0 -and $store.storeClientData.eleanorHelpedTimes -eq 1) 'Cash aid paid twice.'
Finish-Dialogue $cash.Item2
Assert ($ui.currentDialog.plainText -eq 'er_line_cash_aid_1') 'Cash aid used the food-handing dialogue.'
Finish-Dialogue $ui.currentDialog
Assert ([EleanorRomance.RomanceState]::Chapter -eq 7 -and
    [EleanorRomance.RomanceState]::Affection -eq 2) 'Cash aid did not finish like food aid.'
$aidSnapshot=[System.Collections.Generic.Dictionary[string,string]]::new([ModHelper]::TestData)
[ModHelper]::TestData=[System.Collections.Generic.Dictionary[string,string]]::new($aidSnapshot)
$again=[EleanorRomance.EleanorStory]::CreateClient(6)
$store.playerCash=100
$againOpening=Choice-Node $again.mainDialogue
$againAid=Choice-Node $againOpening.choices[0].Item2
Assert (!$againAid.IsChoiceEnabledAt(0)) 'Reloaded aid allowed a duplicate payment.'
'PASS: native 50-credit aid, dynamic funds, persisted deduplication and cash-specific dialogue.'

# Chapter 6 "只问，不给": complete without aid or opening the trade path.
Reset-Run 6
$store.playerCash=100
$c=[EleanorRomance.EleanorStory]::CreateClient(6);Use-Client $c
$opening=Choice-Node $c.mainDialogue
$noFoodChoice=$opening.choices[2]
if($noFoodChoice.Item3){$noFoodChoice.Item3.Invoke()}
Finish-Dialogue $noFoodChoice.Item2
Assert ([EleanorRomance.RomanceState]::Chapter -eq 7 -and
    [EleanorRomance.RomanceState]::NoSaleVisits -eq 1 -and
    ![EleanorRomance.RomanceState]::HardshipAidGiven -and
    ![EleanorRomance.RomanceState]::HardshipCashGiven -and
    $store.playerCash -eq 100) 'Chapter 6 no-aid choice changed money or failed to advance.'
'PASS: chapter 6 "只问，不给" completes without aid.'

# Run the real native CheckStoryLineEleanor rather than a copied rescue calendar.
foreach($early in @($false,$true)){foreach($free in @($false,$true)){
    Reset-Run
    [EleanorRomance.RomanceState]::EarlyStart=$early
    [EleanorRomance.VanillaEleanorBridge]::RecordArrest(8)
    $manager=$store.storeClientManager
    $store.playerCash=499
    $station.dayCounter=41
    $manager.CheckStoryLineEleanor()
    Assert ($manager.clientStack.Count -eq 0) 'Native rescue arrived before two days.'
    $station.dayCounter=42
    $manager.CheckStoryLineEleanor()
    Assert ($manager.clientStack.Count -eq 1 -and $manager.clientStack[0].identifier -eq 'er_story_bail_officer') 'Native officer did not arrive on D+2.'
    $manager.CheckStoryLineEleanor()
    Assert ($manager.clientStack.Count -eq 1) 'Native scheduler queued a duplicate officer.'
    $officer=$manager.clientStack[0];$manager.clientStack.Clear();Use-Client $officer
    $choices=Choice-Node $officer.mainDialogue
    Assert (!$choices.IsChoiceEnabledAt(0)) 'Native paid bail accepted less than 500.'
    [StoreReputation]::TestSecRep=39
    Assert (!$choices.IsChoiceEnabledAt(1)) 'Native free bail accepted reputation below 40.'
    if($free){
        [StoreReputation]::TestSecRep=40
        Assert ($choices.IsChoiceEnabledAt(1)) 'Native reputation bail did not unlock at 40.'
        $choices.choices[1].Item3.Invoke()
        Assert ($store.playerCash -eq 499) 'Free native bail charged money.'
    } else {
        $store.playerCash=500
        Assert ($choices.IsChoiceEnabledAt(0)) 'Native paid bail did not unlock at 500.'
        $choices.choices[0].Item3.Invoke()
        $choices.choices[0].Item3.Invoke()
        Assert ($store.playerCash -eq 0) 'Native bail did not charge exactly once.'
    }
    $store.currentClientInstance=$null
    $manager.CheckStoryLineEleanor()
    Assert ($manager.clientStack.Count -eq 0) 'Freed visitor arrived on the bail day.'
    $station.dayCounter=43
    $manager.CheckStoryLineEleanor()
    Assert ($manager.clientStack.Count -eq 1 -and $manager.clientStack[0].identifier -eq 'er_story_freed') 'Native freed visitor did not arrive on D+3.'
    $freed=$manager.clientStack[0];$manager.clientStack.Clear();Use-Client $freed
    [EleanorRomance.VanillaEleanorBridge]::OnLoaded()
    [EleanorRomance.VanillaEleanorBridge]::OnLoaded()
    Assert ($freed.mainDialogue.startAction -eq $null -and $store.storeClientData.eleanorFreedVisitDay -lt 0) 'Freed visit committed before its dialogue.'
    $savedBail=$store.storeClientData.eleanorBailChoice
    $savedCash=$store.playerCash
    Finish-Dialogue $freed.mainDialogue
    Assert ([EleanorRomance.RomanceState]::Rescued -and ![EleanorRomance.RomanceState]::Arrested -and
        [EleanorRomance.RomanceState]::Chapter -eq 8 -and $store.storeClientData.eleanorFreedVisitDay -eq 43) 'Native release did not resume the saved remake chapter.'
    Finish-Dialogue $freed.mainDialogue
    Assert ($store.playerCash -eq $savedCash -and $store.storeClientData.eleanorBailChoice -eq $savedBail -and
        $store.storeClientData.eleanorHelpedTimes -eq 1) 'Native release replay duplicated accounting.'
}}
'PASS: native scheduler D+2/D+3, 500/40 rules, both starting modes, dedupe and chapter continuation.'

Reset-Run
[EleanorRomance.RomanceState]::OldBlocked=$true
$store.storeClientData.eleanorArrestDay=7
Assert ([EleanorRomance.VanillaEleanorBridge]::PrepareScheduledClient($store.storeClientManager,
    [StoreClient]::new())) 'Preserved vanilla save was blocked.'
[EleanorRomance.VanillaEleanorBridge]::SynchronizeRescue()
Assert ($store.storeClientData.eleanorArrestDay -eq 7) 'Native rescue data changed in a vanilla-only save.'
'PASS: native rescue state is preserved on vanilla-only saves.'

# A native introductory visit due on the same day must not accompany the bail officer.
Reset-Run
$station.dayCounter=21
[EleanorRomance.VanillaEleanorBridge]::RecordArrest(7)
$station.dayCounter=23
$store.storeClientManager.CheckStoryLineEleanor()
Assert ($store.storeClientManager.clientStack.Count -eq 1 -and
    $store.storeClientManager.clientStack[0].identifier -eq 'er_story_bail_officer') 'Vanilla introduction leaked into remake rescue.'
$external=[StoreClient]::new();$external.identifier='eleanor_external';$external.sourceModId='another_mod'
Assert ([EleanorRomance.VanillaEleanorBridge]::PrepareScheduledClient($store.storeClientManager,$external)) 'Queue preparation swallowed an unrelated mod client.'

# Postponement leaves native bail eligibility intact; refusal ends only the remake.
foreach($decline in @($false,$true)){
    Reset-Run
    [EleanorRomance.VanillaEleanorBridge]::RecordArrest(7)
    $station.dayCounter=42
    $manager=$store.storeClientManager;$manager.CheckStoryLineEleanor()
    $officer=$manager.clientStack[0];$manager.clientStack.Clear();Use-Client $officer
    $node=Choice-Node $officer.mainDialogue
    if($decline){$node.choices[2].Item3.Invoke()}else{Finish-Dialogue $node.choices[3].Item2}
    if($officer.OnDismiss){$officer.OnDismiss.Invoke()}
    $store.currentClientInstance=$null
    $station.dayCounter=43
    $manager.CheckStoryLineEleanor()
    if($decline){
        Assert ([EleanorRomance.RomanceState]::RomanceLocked -and
            $manager.clientStack.Count -eq 0) 'Refused bail left a stranded rescue loop.'
    } else {
        Assert ($store.storeClientData.eleanorBailChoice -eq 0 -and
            $manager.clientStack.Count -eq 1) 'Postponed bail could not be offered again.'
    }
}
# An interrupted release does not mark the native visit and is eligible next day.
Reset-Run
[EleanorRomance.VanillaEleanorBridge]::RecordArrest(10)
$store.storeClientData.eleanorBailChoice=1;$store.storeClientData.eleanorBailDay=40
$station.dayCounter=41
$manager=$store.storeClientManager;$manager.CheckStoryLineEleanor()
$interrupted=$manager.clientStack[0];$manager.clientStack.Clear();Use-Client $interrupted
$null=$ui.StartDialogue($interrupted.mainDialogue,$false)
$store.currentClientInstance=$null;$station.dayCounter=42
$manager.CheckStoryLineEleanor()
Assert ($manager.clientStack.Count -eq 1 -and
    $store.storeClientData.eleanorFreedVisitDay -lt 0 -and ![EleanorRomance.RomanceState]::Rescued) 'Interrupted release became ineligible.'
$retry=$manager.clientStack[0];Use-Client $retry;Finish-Dialogue $retry.mainDialogue
Assert ([EleanorRomance.RomanceState]::Chapter -eq 10 -and
    $store.storeClientData.eleanorHelpedTimes -eq 1) 'Release retry skipped a chapter or counted help twice.'
'PASS: queue isolation, external-mod passthrough, postponed/refused bail and interrupted release retry.'

[ItemDirectory]::TestItem=New-Item '1' 1
$locket=[EleanorRomance.Items]::CreateLocket()
Assert ($locket.IsTag('IMPORTANT_TAG')) 'New keepsake did not inherit story-item protection.'
'PASS: keepsake protection.'
. (Join-Path $PSScriptRoot 'test_arrest_speakers.ps1')
if($Rewrite){. (Join-Path $PSScriptRoot 'test_rewritten_routes.ps1')}
if($Maid){
    . (Join-Path $PSScriptRoot 'test_maid_routes.ps1')
    . (Join-Path $PSScriptRoot 'test_project_discount_routes.ps1')
    . (Join-Path $PSScriptRoot 'test_dividend_routes.ps1')
    . (Join-Path $PSScriptRoot 'test_scav_routes.ps1')
}

if($Dual){. (Join-Path $PSScriptRoot 'test_dual_showcase.ps1')}
. (Join-Path $PSScriptRoot 'test_reading_fixes.ps1')
if($ReleaseQA){
    . (Join-Path $PSScriptRoot 'test_release_qa.ps1')
    . (Join-Path $PSScriptRoot 'test_release_qa_schedule.ps1')
}
