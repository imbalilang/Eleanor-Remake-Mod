using System;
using System.Collections.Generic;

namespace EleanorRomance
{
    /// <summary>
    /// Read-only snapshot of vanilla Probably Stolen world state (faction
    /// reputations, shop hard power, starting perks, security scrutiny, and
    /// vanilla side-story milestones). Converges raw vanilla fields into
    /// clean narrative profile tags so dialogue variants stay composable
    /// without combinatorial explosion or any gameplay intrusion.
    /// </summary>
    public static class WorldContext
    {
        private const string FlagPrefix = "er.world.";

        /// <summary>
        /// Optional deterministic override used only by offline regression
        /// suites and F9 diagnostics. Always null during normal gameplay.
        /// </summary>
        public sealed class OverrideState
        {
            public int? LowerRep;
            public int? UpperRep;
            public int? SecurityRep;
            public int? BlackMarketRep;
            public int? RevolutionRep;
            public int? Cash;
            public int? WildFavor;
            public int? SecEvidence;
            public int? SecCrimeValue;
            public bool? PropertyPaid;
            public bool? ShootingUnlocked;
            public bool? ActiveAlarm;
            public bool? HasGunPermit;
            public bool? HasRenovation2Plus;
            public bool? HasSecGraceOrInformant;
            public bool? HasCriminalNetwork;
            public bool? Intimidating;
            public bool? SawyerCrew;
            public bool? ModelCitizen;
            public bool? WildFavorite;
            public bool? NutrifruitSeedsFreed;
            public bool? JacksonInvested;
            public bool? SerpicoDelivered;
            public bool? ButcherClosed;
        }

        public static OverrideState TestOverride;

        // ------------------------------------------------------------------
        // Raw safe readers (vanilla Assembly-CSharp.dll fields)
        // ------------------------------------------------------------------

        public static int LowerRep => TestOverride?.LowerRep ?? StoryEngine.LlRep();
        public static int UpperRep => TestOverride?.UpperRep ?? StoryEngine.UlRep();
        public static int SecurityRep => TestOverride?.SecurityRep ?? StoryEngine.SecRep();
        public static int BlackMarketRep => TestOverride?.BlackMarketRep ?? StoryEngine.BmRep();
        public static int RevolutionRep => TestOverride?.RevolutionRep ?? StoryEngine.RevRep();

        public static int Cash
        {
            get
            {
                if (TestOverride?.Cash != null) return TestOverride.Cash.Value;
                try { return PlayerStore.Instance != null ? PlayerStore.Instance.GetCash() : 0; }
                catch { return 0; }
            }
        }

        public static int WildFavor
        {
            get
            {
                if (TestOverride?.WildFavor != null) return TestOverride.WildFavor.Value;
                try { return PlayerStore.Instance != null ? PlayerStore.Instance.wildFavor : 0; }
                catch { return 0; }
            }
        }

        public static bool IsPropertyPaid
        {
            get
            {
                if (TestOverride?.PropertyPaid != null) return TestOverride.PropertyPaid.Value;
                try { return PlayerStore.Instance != null && PlayerStore.Instance.IsPropertyPaid; }
                catch { return false; }
            }
        }

        public static bool IsShootingUnlocked
        {
            get
            {
                if (TestOverride?.ShootingUnlocked != null) return TestOverride.ShootingUnlocked.Value;
                try { return PlayerStore.Instance != null && PlayerStore.Instance.isShootingUnlocked; }
                catch { return false; }
            }
        }

        public static bool HasActiveAlarm
        {
            get
            {
                if (TestOverride?.ActiveAlarm != null) return TestOverride.ActiveAlarm.Value;
                try
                {
                    if (PlayerStore.Instance == null) return false;
                    GameItem alarm = MachineAlarm.FindAlarmeItem();
                    return alarm != null && MachineAlarm.GetAlarmePerformance(alarm) > 0;
                }
                catch { return false; }
            }
        }

        public static int SecEvidenceLevel
        {
            get
            {
                if (TestOverride?.SecEvidence != null) return TestOverride.SecEvidence.Value;
                try { return PlayerStore.Instance?.secData != null ? PlayerStore.Instance.secData.evidenceLevel : 0; }
                catch { return 0; }
            }
        }

        public static int SecCrimeValue
        {
            get
            {
                if (TestOverride?.SecCrimeValue != null) return TestOverride.SecCrimeValue.Value;
                try { return PlayerStore.Instance?.secData != null ? PlayerStore.Instance.secData.GetTotalCrimeValue() : 0; }
                catch { return 0; }
            }
        }

        public static bool HasStartingPerk(string perkId)
        {
            if (string.IsNullOrEmpty(perkId)) return false;
            if (TestOverride != null)
            {
                if (perkId == StartingPerkList.INTIMIDATING && TestOverride.Intimidating.HasValue) return TestOverride.Intimidating.Value;
                if (perkId == StartingPerkList.SAWYER_CREW && TestOverride.SawyerCrew.HasValue) return TestOverride.SawyerCrew.Value;
                if (perkId == StartingPerkList.MODEL_CITIZEN && TestOverride.ModelCitizen.HasValue) return TestOverride.ModelCitizen.Value;
                if (perkId == StartingPerkList.WILD_FAVORITE && TestOverride.WildFavorite.HasValue) return TestOverride.WildFavorite.Value;
            }
            try
            {
                List<StartingPerk> perks = PlayerStore.Instance?.startingPerks;
                if (perks == null) return false;
                for (int i = 0; i < perks.Count; i++)
                {
                    StartingPerk p = perks[i];
                    if (p != null && string.Equals(p.id, perkId, StringComparison.OrdinalIgnoreCase))
                        return true;
                }
                return false;
            }
            catch { return false; }
        }

        public static bool HasNetworkUpgrade(string upgradeId)
        {
            if (string.IsNullOrEmpty(upgradeId)) return false;
            try
            {
                Dictionary<string, NetworkUpgrade> dict = PlayerStore.Instance?.networkUpgrade;
                if (dict == null || !dict.TryGetValue(upgradeId, out NetworkUpgrade upg) || upg == null)
                    return false;
                return upg.IsUnlocked();
            }
            catch { return false; }
        }

        private static bool HasGunPermitUpgrade =>
            TestOverride?.HasGunPermit ?? (
                HasNetworkUpgrade(NetworkUpgrade.GUN_PERMIT_I)
                || HasNetworkUpgrade(NetworkUpgrade.GUN_PERMIT_II)
                || HasNetworkUpgrade(NetworkUpgrade.GUN_PERMIT_III));

        private static bool HasRenovation2Plus =>
            TestOverride?.HasRenovation2Plus ?? (
                HasNetworkUpgrade(NetworkUpgrade.RENOVATION2)
                || HasNetworkUpgrade(NetworkUpgrade.RENOVATION3));

        private static bool HasSecGraceOrInformant =>
            TestOverride?.HasSecGraceOrInformant ?? (
                HasNetworkUpgrade(NetworkUpgrade.SEC_GRACE)
                || HasNetworkUpgrade(NetworkUpgrade.INSPECTION_INFORMANT));

        private static bool HasCriminalNetwork =>
            TestOverride?.HasCriminalNetwork ?? HasNetworkUpgrade(NetworkUpgrade.CRIMINEL_NETWORK);

        // ------------------------------------------------------------------
        // Vanilla side-story & world state flags
        // ------------------------------------------------------------------

        public static bool HasNutrifruitSeedsFreed
        {
            get
            {
                if (TestOverride?.NutrifruitSeedsFreed != null) return TestOverride.NutrifruitSeedsFreed.Value;
                try { return PlayerStore.Instance?.storeClientData != null && PlayerStore.Instance.storeClientData.nutrifruitSeedsFreed; }
                catch { return false; }
            }
        }

        public static bool HasJacksonInvestment
        {
            get
            {
                if (TestOverride?.JacksonInvested != null) return TestOverride.JacksonInvested.Value;
                try { return (PlayerStore.Instance?.storeClientData?.jacksonInvestment ?? 0) > 0; }
                catch { return false; }
            }
        }

        public static bool HasSerpicoDelivered
        {
            get
            {
                if (TestOverride?.SerpicoDelivered != null) return TestOverride.SerpicoDelivered.Value;
                try { return PlayerStore.Instance?.storeClientData != null && PlayerStore.Instance.storeClientData.serpicoLetterDelivered; }
                catch { return false; }
            }
        }

        public static bool HasButcherClosed
        {
            get
            {
                if (TestOverride?.ButcherClosed != null) return TestOverride.ButcherClosed.Value;
                try
                {
                    StoreClientData data = PlayerStore.Instance?.storeClientData;
                    return data != null && (data.isButcherHuntOver || data.butcherArrestedDay >= 0);
                }
                catch { return false; }
            }
        }

        // ------------------------------------------------------------------
        // Converged 6 narrative profile tags (matching vanilla perk tiers)
        // ------------------------------------------------------------------

        /// <summary>Lower Level clout / street deterrence (LL >= 60, BM >= 60, or intimidating/sawyer_crew).</summary>
        public static bool HasStreetClout =>
            LowerRep >= 60
            || BlackMarketRep >= 60
            || HasStartingPerk(StartingPerkList.INTIMIDATING)
            || HasStartingPerk(StartingPerkList.SAWYER_CREW);

        /// <summary>Vanilla LLTIGHTLIPS tier (LL >= 80): neighbors keep silent and protect the shop.</summary>
        public static bool IsLowerTightLips => LowerRep >= 80;

        /// <summary>Vanilla LLPILLAR tier (LL >= 100): revered community pillar.</summary>
        public static bool IsLowerPillar => LowerRep >= 100;

        /// <summary>Black Market broker/peer respect (BM >= 40 or Criminal Network).</summary>
        public static bool HasBlackMarketRespect => BlackMarketRep >= 40 || HasCriminalNetwork;

        /// <summary>Security Department standing (Sec >= 60, Sec Grace, or Inspection Informant).</summary>
        public static bool HasSecStanding => SecurityRep >= 60 || HasSecGraceOrInformant;

        /// <summary>Early-chapter Security credibility (Sec >= 40, Model Citizen, or HasSecStanding).</summary>
        public static bool HasSecTrustEarly =>
            SecurityRep >= 40 || HasStartingPerk(StartingPerkList.MODEL_CITIZEN) || HasSecStanding;

        /// <summary>Shop has real weapon deterrence (shooting unlocked or gun permit).</summary>
        public static bool HasGunDeterrence => IsShootingUnlocked || HasGunPermitUpgrade;

        /// <summary>Shop has either armed deterrence or a working alarm system.</summary>
        public static bool IsArmedOrAlarmed => HasGunDeterrence || HasActiveAlarm;

        /// <summary>Upper Level prestige (UL >= 60, UL_GOSSIP tier).</summary>
        public static bool HasUpperPrestige => UpperRep >= 60;

        /// <summary>Upper Level household name (UL >= 80, UL_HOUSEHOLD_NAME tier).</summary>
        public static bool IsUpperHousehold => UpperRep >= 80;

        /// <summary>Shop is clearly established (bought property, Renovation II+, or >= 8000 cash).</summary>
        public static bool IsShopEstablished => IsPropertyPaid || HasRenovation2Plus || Cash >= 8000;

        /// <summary>Close relationship with Wilde (Wild Favorite perk or high favor).</summary>
        public static bool IsWildeClose => HasStartingPerk(StartingPerkList.WILD_FAVORITE) || WildFavor >= 5;

        /// <summary>Revolution quartermaster/friend standing (Rev >= 40).</summary>
        public static bool IsRevTrusted => RevolutionRep >= 40;

        /// <summary>Active Security investigation pressure (evidence >= 30/100 or crime >= 500).</summary>
        public static bool IsUnderSecScrutiny => SecEvidenceLevel >= 30 || SecCrimeValue >= 500;

        // ------------------------------------------------------------------
        // One-time world-linkage event flags (stored in native modData)
        // ------------------------------------------------------------------

        public static bool TipoffDone
        {
            get => GetFlag("ll_tipoff_done");
            set => SetFlag("ll_tipoff_done", value);
        }

        public static bool MilestoneShown(string id) => GetFlag("ms." + id);
        public static void MarkMilestoneShown(string id) => SetFlag("ms." + id, true);

        public static bool GetFlag(string key)
        {
            try { return ModHelper.GetModDataBool(ModConstants.ModId, FlagPrefix + key, false); }
            catch { return false; }
        }

        public static void SetFlag(string key, bool value)
        {
            try { ModHelper.SetModDataBool(ModConstants.ModId, FlagPrefix + key, value); }
            catch { }
        }

        public static void Reset()
        {
            TestOverride = null;
            TipoffDone = false;
            foreach (string id in new[] { "ll_pillar", "ul_household", "property_paid", "seeds_freed", "npc_jackson", "npc_serpico", "npc_butcher" })
                SetFlag("ms." + id, false);
        }

        public static string Summary()
        {
            return "LL=" + LowerRep + " UL=" + UpperRep + " Sec=" + SecurityRep
                + " BM=" + BlackMarketRep + " Rev=" + RevolutionRep
                + " Clout=" + HasStreetClout + " Pillar=" + IsLowerPillar
                + " SecStand=" + HasSecStanding + " Armed=" + IsArmedOrAlarmed
                + " ULPre=" + HasUpperPrestige + " Estab=" + IsShopEstablished
                + " RevTrust=" + IsRevTrusted + " Scrutiny=" + IsUnderSecScrutiny
                + " Tipoff=" + TipoffDone;
        }
    }
}
