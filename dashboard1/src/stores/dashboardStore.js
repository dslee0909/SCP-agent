import { create } from 'zustand';
import { analyzeWafer, getChambers, getLots, getSensors, streamAnalysis } from '../services/api';

const firstKey = (obj) => Object.keys(obj || {})[0] || '';

export const useDashboardStore = create((set, get) => ({
  chambers: {},
  selectedChamberId: '',
  lots: [],
  selectedLotId: '',
  selectedWaferId: '',
  sensors: null,
  analysis: null,
  reportText: '',
  activeFlowStep: -1,
  loading: {
    chambers: false,
    lots: false,
    sensors: false,
    analysis: false,
  },

  loadChambers: async () => {
    set((state) => ({ loading: { ...state.loading, chambers: true } }));
    const chambers = await getChambers();
    const selectedChamberId = get().selectedChamberId || firstKey(chambers);
    set((state) => ({
      chambers,
      selectedChamberId,
      loading: { ...state.loading, chambers: false },
    }));
    if (selectedChamberId) {
      await get().selectChamber(selectedChamberId);
    }
  },

  selectChamber: async (chamberId) => {
    set((state) => ({
      selectedChamberId: chamberId,
      selectedLotId: '',
      selectedWaferId: '',
      activeFlowStep: -1,
      loading: { ...state.loading, lots: true, sensors: true },
    }));
    const [lots, sensors] = await Promise.all([getLots(chamberId), getSensors(chamberId)]);
    const firstLot = lots?.[0] || {};
    set((state) => ({
      lots: lots || [],
      sensors,
      selectedLotId: firstLot.lot_id || firstLot.lot || '',
      selectedWaferId: firstLot.wafer_id || firstLot.wafer || firstLot.map_file || '',
      loading: { ...state.loading, lots: false, sensors: false },
    }));
  },

  selectLot: (lotId) => {
    const lot = get().lots.find((item) => (item.lot_id || item.lot) === lotId) || {};
    set({
      selectedLotId: lotId,
      selectedWaferId: lot.wafer_id || lot.wafer || lot.map_file || get().selectedWaferId,
    });
  },

  setWafer: (waferId) => set({ selectedWaferId: waferId }),

  runAnalysis: async () => {
    const { selectedChamberId, selectedLotId, selectedWaferId } = get();
    if (!selectedChamberId || !selectedWaferId) return;
    set((state) => ({
      analysis: null,
      reportText: '',
      activeFlowStep: 0,
      loading: { ...state.loading, analysis: true },
    }));
    const payload = {
      chamberId: selectedChamberId,
      lotId: selectedLotId,
      waferId: selectedWaferId,
    };
    const timers = [0, 520, 1100, 1720, 2320, 2920].map((delay, idx) =>
      window.setTimeout(() => set({ activeFlowStep: idx }), delay),
    );
    const analysis = await analyzeWafer(payload);
    set((state) => ({
      analysis,
      loading: { ...state.loading, analysis: false },
      activeFlowStep: 5,
    }));
    await streamAnalysis({
      ...payload,
      onToken: (token) => set((state) => ({ reportText: `${state.reportText}${token}` })),
    });
    timers.forEach(window.clearTimeout);
  },
}));
