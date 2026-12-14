#Berekening voor de  simulator
from math import ceil
#import math
import numpy as np
from scipy.stats import norm

Boltzmann = 1.380649e-23   # J/K

def symbooltijd(sf, bb):
    symbool_tijd = (2**sf)/(bb*1000)
    return symbool_tijd

def preambleduur(n_preamble, symbool_tijd):
    preambletijd = (n_preamble + 4.25) * symbool_tijd
    return preambletijd

def min_preamble_sf(sf, n_preamble):
    # Bij SF5 en SF6 minimaal 12 symbolen (AN1200.13); bij SF < 5 verdubbelt de benodigde preamble per stap voor gelijke detectie-energie
    if sf >= 7:
        return n_preamble
    elif sf in (5, 6):
        return max(n_preamble, 12)
    else:
        return max(n_preamble, 12 * (2 ** (5 - sf)))

def payload_sym(pl, sf, CRC, H, CR, DE):
    payload_symbool = 8 + max(ceil((8*pl - 4*sf + 28 +16*CRC - 20*H)/(4*(sf - 2*DE)) )*(CR + 4),0)

    return payload_symbool

def payloadduur(payload_symbool, symbool_tijd):
    payloadtijd = payload_symbool * symbool_tijd
    return payloadtijd

def pakketduur(preambletijd, payloadtijd):
    pakkettijd = preambletijd + payloadtijd
    return pakkettijd

def vermogen_transmissie(spanning, stroom):
    return spanning * stroom

def energie_transmissie(vermogen_transmissie, pakketduur):
    return vermogen_transmissie * pakketduur

def p_ontvangen(p_tx, PL):
    return p_tx - PL

OMGEVING = {    #data komt uit de (tabel 4) # Characterization of LoRa Point-to-Point Path-Loss:Measurement Campaigns and Modeling Considering Censored Data (Gilles Callebaut & Liesbet Van der Perre)
    "Stedelijk":    {"pl_d0": 74.85, "n": 2.75, "sigma": 11.25},        #ML schatting
    "Kust":  {"pl_d0": 43.96, "n": 3.62, "sigma": 27.51},
    "Bosrijk": {"pl_d0": 95.52, "n": 2.03, "sigma": 6.87},
}

def shadowing(sigma):
    return np.random.normal(0, sigma) # normaalverdeling


def pathloss(pl_d0, n, d, chi=0.0, d0 = 1.0 ): #G. Callebaut paper
    return pl_d0 + 10 * n * np.log10(d / d0) + chi

# Gevoeligheid @125 kHz: SF7-12 uit Callebaut & Van der Perre tabel 1; SF5-6 uit STM32WL datasheet; SF1-4 theoretische extrapolatie (-2.5 dB/stap)
RSS_MIN = {
    1: -108.0,
    2: -110.5,
    3: -113.0,
    4: -115.5,
    5: -118.0,
    6: -120.5,
    7: -123.0,
    8: -126.0,
    9: -129.0,
    10: -132.0,
    11: -133.0,
    12: -136.0
}

STROOM_PTX = { # Stroomverbruik tijdens TX [mA] bij 3.3V SMPS volgens zendvermogen [dBm] (STM32WL datasheet)
    -4: 15,
    0: 18,
    5: 24,
    10: 32,
    14: 45,
    17: 68,
    20: 95
}

def rss_min_bb(sf, bb):
    return RSS_MIN[sf] + 10 * np.log10(bb / 125.0)

def pl_drempel(p_tx, sf, bb=125.0):
    return p_tx - rss_min_bb(sf, bb)          # maximaal path loss dat nog gedemoduleerd wordt

def per(pl_m, pl_th, sigma):
    return 100 * (1 - norm.cdf((pl_th - pl_m) / sigma))     # in %

def max_afstand_per(pl_d0, n, sigma, pl_th, doel_per, d0=1.0):
    z = norm.ppf(1 - (doel_per / 100.0))
    pl_m_max = pl_th - sigma * z
    return d0 * (10 ** ((pl_m_max - pl_d0) / (10.0 * n)))

def vind_optimale_instellingen(e_beschikbaar_uJ, doel_per, spanning, pl, n_preamble, CRC, H, CR, omgeving_naam, d0=1.0, atypisch_sf=False):
    pl_d0 = OMGEVING[omgeving_naam]["pl_d0"]
    n     = OMGEVING[omgeving_naam]["n"]
    sigma = OMGEVING[omgeving_naam]["sigma"]

    bb_opties = [7.8, 10.4, 15.6, 20.8, 31.25, 41.7, 62.5, 125, 250, 500]
    sf_min = 1 if atypisch_sf else 5
    resultaten = []

    for sf_kand in range(sf_min, 13):
        n_pre_eff = min_preamble_sf(sf_kand, n_preamble)

        for bb_kand in bb_opties:
            t_sym = symbooltijd(sf_kand, bb_kand)
            de_kand = 1 if (t_sym * 1000) >= 16.0 else 0

            t_pre = preambleduur(n_pre_eff, t_sym)
            n_pay = payload_sym(pl, sf_kand, CRC, H, CR, de_kand)
            t_pay = payloadduur(n_pay, t_sym)
            t_pak = pakketduur(t_pre, t_pay)

            for p_tx_kand, stroom_mA in STROOM_PTX.items():
                p_verm = vermogen_transmissie(spanning, stroom_mA / 1000.0)
                e_kost_uJ = energie_transmissie(p_verm, t_pak) * 1e6

                if e_kost_uJ <= e_beschikbaar_uJ:
                    pl_th = pl_drempel(p_tx_kand, sf_kand, bb_kand)
                    d_max = max_afstand_per(pl_d0, n, sigma, pl_th, doel_per, d0)

                    resultaten.append({
                        "SF": sf_kand,
                        "Type": "Theoretisch" if sf_kand < 5 else "Hardware (STM32WL)",
                        "Preamble": n_pre_eff,
                        "Bandbreedte [kHz]": bb_kand,
                        "Zendvermogen [dBm]": p_tx_kand,
                        "Stroom [mA]": stroom_mA,
                        "Time on Air [ms]": round(t_pak * 1000, 3),
                        "Energie kost [µJ]": round(e_kost_uJ, 2),
                        "Max afstand [m]": round(d_max, 1)
                    })

    resultaten.sort(key=lambda x: x["Max afstand [m]"], reverse=True)
    return resultaten


SNR_MIN = {
    1: 7.5,
    2: 5.0,
    3: 2.5,
    4: 0.0,
    5: -2.5,
    6: -5.0,
    7: -7.5,
    8: -10,
    9: -12.5,
    10: -15,
    11: -17.5,
    12: -20
}   # (waardes voor @125kHz bandbreedte) data komt van Tabel 1 van Characterization of LoRa Point-to-Point Path-Loss:Measurement Campaigns and Modeling Considering Censored Data (Gilles Callebaut & Liesbet Van der Perre)

def ruisvloer(bb, T, nf=7.0):           #uit datasheet van stm RSSI and SNR for LoRa modulation on STM32WL5x/Ex microcontrollers
    return 10 * np.log10(Boltzmann * T * 1000) + 10 * np.log10(bb*1000) + nf    #met DB_@1Hz = 1            #*1000 om naar miliwatt om te zetten (dBm)