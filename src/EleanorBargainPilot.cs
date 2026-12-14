using System;
using System.Reflection;
using HarmonyLib;

namespace EleanorRomance
{
    /// <summary>
    /// Live native BargainUIManager class-contrast reactions across all Eleanor,
    /// Lydia, and Sophia trade visits in the mod. Mutates returned Dialogue text
    /// in-place and attaches matching expression cues without adding new UI or
    /// modifying bargain math. Ordinary NPCs, non-romance mod NPCs (uncle/thug/
    /// broker/Wilde/buyers), and other mods are never touched.
    /// </summary>
    internal static class EleanorBargainPilot
    {
        internal const string PilotClientId = "er_story_ch3";
        internal static bool Enabled = true;

        private static readonly FieldInfo TrackedClientField =
            AccessTools.Field(typeof(BargainUIManager), "trackedClient");

        internal static bool TryResolvePool(
            BargainUIManager ui,
            out string pool,
            out string speakerName,
            out bool isSeller,
            out bool attachExpr)
        {
            pool = null;
            speakerName = null;
            isSeller = false;
            attachExpr = false;

            if (!Enabled || !RomanceState.StoryActive || ReferenceEquals(ui, null))
                return false;

            StoreClient client = TrackedClientField?.GetValue(ui) as StoreClient
                ?? PlayerStore.Instance?.currentClientInstance?.GetClientBlueprint();
            if (client == null || string.IsNullOrEmpty(client.identifier))
                return false;
            if (!client.identifier.StartsWith("er_story_", StringComparison.Ordinal))
                return false;

            string id = client.identifier;
            isSeller = client.clientIntent == StoreClient.ClientIntent.SELL;

            string eleanorName = L.Eleanor;
            string lydiaName = L.Get("er_name_lydia");
            string sophiaName = L.Get("er_name_sophia");
            string motherName = L.Get("er_name_mother");

            if (string.Equals(client.displayName, sophiaName, StringComparison.Ordinal)
                || string.Equals(client.displayName, motherName, StringComparison.Ordinal))
            {
                pool = "sophia";
                speakerName = client.displayName;
                attachExpr = false;
                return true;
            }
            if (string.Equals(client.displayName, lydiaName, StringComparison.Ordinal))
            {
                pool = "lydia";
                speakerName = lydiaName;
                attachExpr = false;
                return true;
            }
            if (!string.Equals(client.displayName, eleanorName, StringComparison.Ordinal))
                return false;

            speakerName = eleanorName;
            attachExpr = true;

            if (string.Equals(id, PilotClientId, StringComparison.Ordinal))
            {
                pool = "ch3";
                return true;
            }
            if (id.StartsWith("er_story_revv2_", StringComparison.Ordinal)
                || id.StartsWith("er_story_cg_rev_", StringComparison.Ordinal)
                || (RevolutionV2State.Enabled && id.StartsWith("er_story_post_", StringComparison.Ordinal)))
            {
                pool = "rev";
                return true;
            }
            if (id.StartsWith("er_story_v2_", StringComparison.Ordinal)
                || id.StartsWith("er_story_biz_", StringComparison.Ordinal)
                || id.StartsWith("er_story_cg_maid_", StringComparison.Ordinal)
                || (MaidState.Active && id.StartsWith("er_story_post_", StringComparison.Ordinal)))
            {
                pool = "maid";
                return true;
            }
            if (id.StartsWith("er_story_love_", StringComparison.Ordinal)
                || id.StartsWith("er_story_dual_", StringComparison.Ordinal)
                || id.StartsWith("er_story_cg_love_", StringComparison.Ordinal)
                || id.StartsWith("er_story_cg_dual_", StringComparison.Ordinal)
                || id.StartsWith("er_story_ep", StringComparison.Ordinal)
                || id.StartsWith("er_story_post_", StringComparison.Ordinal))
            {
                pool = "romance";
                return true;
            }

            pool = "common";
            return true;
        }

        internal static void OverrideLine(Dialogue dialog, string speakerName, string locKey, string expr, bool attachExpr)
        {
            if (dialog == null || string.IsNullOrEmpty(locKey)) return;
            dialog.SetText(speakerName, L.Get(locKey));
            DialogueSpeakers.Mark(dialog);
            if (attachExpr && !string.IsNullOrEmpty(expr))
                PortraitExpression.ApplyDirect(dialog, expr, speakerName);
        }

        internal static string KeyFor(string pool, string slot)
            => pool == "ch3" ? "er_ch3_bargain_" + slot : "er_bargain_" + pool + "_" + slot;
    }

    [HarmonyPatch(typeof(BargainUIManager), "CreateAcceptGratefulDialog")]
    internal static class BargainPilotGratefulPatch
    {
        private static void Postfix(BargainUIManager __instance, int percent, Dialogue __result)
        {
            if (!EleanorBargainPilot.TryResolvePool(__instance, out string pool, out string speaker, out bool isSeller, out bool attachExpr))
                return;
            bool high = percent >= 20;
            string slot;
            if (pool == "ch3")
                slot = high ? "markup_high" : "markup_low";
            else if (isSeller)
                slot = high ? "sell_up_hi" : "sell_up_lo";
            else
                slot = high ? "buy_dn_hi" : "buy_dn_lo";

            string expr = pool == "ch3" || pool == "common"
                ? (high ? "tsun" : "soft")
                : (high ? "smile" : "soft");
            EleanorBargainPilot.OverrideLine(__result, speaker, EleanorBargainPilot.KeyFor(pool, slot), expr, attachExpr);
        }
    }

    [HarmonyPatch(typeof(BargainUIManager), "CreateAcceptReluctantDialog")]
    internal static class BargainPilotReluctantPatch
    {
        private static void Postfix(BargainUIManager __instance, int percent, Dialogue __result)
        {
            if (!EleanorBargainPilot.TryResolvePool(__instance, out string pool, out string speaker, out bool isSeller, out bool attachExpr))
                return;
            bool high = percent >= 20;
            string slot;
            if (pool == "ch3")
                slot = high ? "lowball_high" : "lowball_low";
            else if (isSeller)
                slot = high ? "sell_dn_hi" : "sell_dn_lo";
            else
                slot = high ? "buy_up_hi" : "buy_up_lo";

            string expr = high ? "angry" : "tsun";
            EleanorBargainPilot.OverrideLine(__result, speaker, EleanorBargainPilot.KeyFor(pool, slot), expr, attachExpr);
        }
    }

    [HarmonyPatch(typeof(BargainUIManager), "CreateRejectDialog")]
    internal static class BargainPilotRejectPatch
    {
        private static void Postfix(BargainUIManager __instance, Dialogue __result)
        {
            if (!EleanorBargainPilot.TryResolvePool(__instance, out string pool, out string speaker, out _, out bool attachExpr))
                return;
            string expr = pool == "rev" ? "serious" : "angry";
            EleanorBargainPilot.OverrideLine(__result, speaker, EleanorBargainPilot.KeyFor(pool, "reject"), expr, attachExpr);
        }
    }

    [HarmonyPatch(typeof(BargainUIManager), "CreateLeaveDialog")]
    internal static class BargainPilotLeavePatch
    {
        private static void Postfix(BargainUIManager __instance, Dialogue __result)
        {
            if (!EleanorBargainPilot.TryResolvePool(__instance, out string pool, out string speaker, out _, out bool attachExpr))
                return;
            EleanorBargainPilot.OverrideLine(__result, speaker, EleanorBargainPilot.KeyFor(pool, "leave"), "angry", attachExpr);
        }
    }

    [HarmonyPatch(typeof(BargainUIManager), "CreateInnocentBlackmailDialog")]
    internal static class BargainPilotBlackmailPatch
    {
        private static void Postfix(BargainUIManager __instance, Dialogue __result)
        {
            if (!EleanorBargainPilot.TryResolvePool(__instance, out string pool, out string speaker, out _, out bool attachExpr))
                return;
            EleanorBargainPilot.OverrideLine(__result, speaker, EleanorBargainPilot.KeyFor(pool, "blackmail"), "angry", attachExpr);
        }
    }

    [HarmonyPatch(typeof(BargainUIManager), "CreateFalseThreatenDialog")]
    internal static class BargainPilotThreatenPatch
    {
        private static void Postfix(BargainUIManager __instance, Dialogue __result)
        {
            if (!EleanorBargainPilot.TryResolvePool(__instance, out string pool, out string speaker, out _, out bool attachExpr))
                return;
            EleanorBargainPilot.OverrideLine(__result, speaker, EleanorBargainPilot.KeyFor(pool, "threaten"), "serious", attachExpr);
        }
    }
}
