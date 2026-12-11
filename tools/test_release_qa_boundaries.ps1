# Rendering/placement boundaries only. Story graphs, cash, choices and state remain real.
$qaStore=GetCType $game 'PlayerStore'
$qaStock=[Mono.Cecil.FieldDefinition]::new('TestReleaseStock',[Mono.Cecil.FieldAttributes]'Public,Static',
    $game.MainModule.ImportReference([System.Collections.Generic.List[string]]))
$qaStore.Fields.Add($qaStock)
$qaPlacement=$qaStore.Methods | Where-Object {
    $_.Name -eq 'TryAddDirectSellingItemToTable' -and $_.Parameters[0].ParameterType.FullName -eq 'GameItem'
} | Select-Object -First 1
$il=Body $qaPlacement
$blockedItem=[Mono.Cecil.FieldDefinition]::new('TestBlockedItem',[Mono.Cecil.FieldAttributes]'Public,Static',$game.MainModule.TypeSystem.String)
$qaStore.Fields.Add($blockedItem)
$place=[Mono.Cecil.Cil.Instruction]::Create([Mono.Cecil.Cil.OpCodes]::Ldsfld,$qaStock)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_1)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Callvirt,(Method $game 'GameItem' 'get_identifier'))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldsfld,$blockedItem)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Call,$game.MainModule.ImportReference([string].GetMethod('op_Equality',[type[]]@([string],[string]))))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Brfalse,$place)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldc_I4_0)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
$il.Append($place)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_1)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Callvirt,(Method $game 'GameItem' 'get_identifier'))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Callvirt,$game.MainModule.ImportReference([System.Collections.Generic.List[string]].GetMethod('Add')))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldc_I4_1)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
# Scene assets normally populate the native loot tables. Supply controlled draws.
$roll=[Mono.Cecil.FieldDefinition]::new('TestStockDraw',[Mono.Cecil.FieldAttributes]'Public,Static',
    $game.MainModule.ImportReference([Func[string,string]]))
(GetCType $game 'TableMaster').Fields.Add($roll)
$il=Body (Method $game 'TableMaster' 'Roll')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldsfld,$roll)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_0)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Callvirt,$game.MainModule.ImportReference([Func[string,string]].GetMethod('Invoke')))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
$il=Body (Method $game 'StartingPerk' 'IsPerkActive')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldc_I4_0)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
$il=Body (Method $game 'StoreClientList' 'AddScavGeneralStock')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldsfld,$qaStock)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldstr,'native_scav_stock')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Callvirt,$game.MainModule.ImportReference([System.Collections.Generic.List[string]].GetMethod('Add')))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
$il=Body (Method $game 'PlantList' 'FreeNutrifruit')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Call,(Method $game 'PlayerStore' 'get_Instance'))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldfld,(($qaStore.Fields | Where-Object Name -eq 'storeClientData' | Select-Object -First 1)))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldc_I4_1)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Stfld,(((GetCType $game 'StoreClientData').Fields | Where-Object Name -eq 'nutrifruitSeedsFreed' | Select-Object -First 1)))
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
Ret $mod 'EleanorRomance.MetaProgress' 'UnlockTrueEnding'
if(!$ChapterNight){Ret $mod 'EleanorRomance.LoveA2Closing' 'CloseAndSleep'}
# This fixture has no native reputation/perk tree. Economy and native quotes
# run in the separate -Maid suite; schedule replays use the neutral cash quote.
$il=Body (Method $mod 'EleanorRomance.MaidProjects' 'NativePrice')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldarg_0)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
Ret $game 'StoreClientManager' 'TrackClient'
$il=Body (Method $game 'StoreClientManager' 'IsClientBlockedByKnownSnitch')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldc_I4_0)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
$il=Body (Method $mod 'EleanorRomance.EndingPageUI' 'ShowRoutePage')
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ldc_I4_0)
$il.Emit([Mono.Cecil.Cil.OpCodes]::Ret)
