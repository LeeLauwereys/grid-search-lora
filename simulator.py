import streamlit as st
from berekeningen import *
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
import pandas as pd
import altair as alt     

import plotly.graph_objects as go #voor de zone

st.set_page_config(layout="wide", page_title="One-time transmission LoRa Sim")

st.title("One-time transmission LoRa Sim")
#st.caption("Modulaire simulatie voor single-event LoRa transmissie — elke parameter en formule is gekoppeld aan de onderliggende literatuur en datasheets.")

# constanten
d0 = 1 # Characterization of LoRa Point-to-Point Path-Loss:Measurement Campaigns and Modeling Considering Censored Data (Gilles Callebaut & Liesbet Van der Perre)
spanning = 3.3 # chip afhankelijk (V)

# Hoofdindeling: Links de 4 parameter-blokken (2x2), Rechts de visualisatie
links, rechts = st.columns([1.15, 1.35], gap="large")

with links:
    # Bovenste rij blokken: Modem & Packet
    rij1_col1, rij1_col2 = st.columns(2)

    # ==========================================
    # BLOK 1: MODEM (LoRa instellingen)
    # ==========================================
    with rij1_col1:
        with st.container(border=True):
            st.subheader("1. Modem (LoRa)")

            atypisch_sf = st.toggle("Atypische SF (SF1–SF4)", value=False)

            sf = st.slider(
                "Spreading Factor",     # tijdsduur van een symbool
                min_value=1 if atypisch_sf else 5,
                max_value=12,
                value=7
            )

            # bb = st.slider(              #afhankelijk van de gekozen LoRa-chip (alle mogelijke keuze)
            #     "Bandbreedte [kHz]",
            #     min_value=7.8,
            #     max_value=500.0,
            #     value=7.8,
            # )
            bb = st.select_slider(
                "Bandbreedte [kHz]",
                options=[7.8, 10.4, 15.6, 20.8, 31.25, 41.7, 62.5, 125, 250, 500], #vaste instelbare keuzes
                value=125
            )

            n_preamble = st.slider(              #lengte van de preamble is afhankelijk van de gekozen LoRa-chip
                "Preamble lengte",
                min_value=0,            
                max_value=200 if atypisch_sf else 20,
                value=8
            )

            n_pre_actueel = min_preamble_sf(sf, n_preamble)
            if n_pre_actueel > n_preamble:
                st.caption(f"Minimum preamble voor SF{sf} verhoogd naar {n_pre_actueel} symbolen.")

            st.divider()
            st.write("Symbooltijd:", f"**{round(symbooltijd(sf, bb) * 1000, 3)} ms**")
            st.write("Preambletijd:", f"**{round(preambleduur(n_pre_actueel, symbooltijd(sf, bb)) * 1000, 3)} ms**")

    # ==========================================
    # BLOK 2: PACKET (Frame opbouw & Time on Air)
    # ==========================================
    with rij1_col2:
        with st.container(border=True):
            st.subheader("2. Packet")


            pl = st.slider(
                "Payload lengte [bytes]",     
                min_value=0,
                max_value=255,
                value=1
            )

            header_keuze = st.radio(
                "Header modus",
                ["enable header", "disable header"],
                index=1,
                horizontal=True
            )
            H = 0 if header_keuze == "enable header" else 1 # H = 0: header aan, H = 1: geen header; geen header als je al weet hoe het eruit zal zien

            CRC_keuze = st.radio(
                "CRC (Cyclic Redundancy Check)",
                ["enable CRC", "disable CRC"],
                index=1,
                horizontal=True
            )
            CRC = 0 if CRC_keuze == "disable CRC" else 1

            CR_keuze = st.selectbox(
                "Code rate keuze",
                ("4/5", "4/6", "4/7", "4/8")
            )
            CR = (1 if CR_keuze == "4/5"                  #of gebruik maken van een dictionary
                  else 2 if CR_keuze == "4/6" 
                  else 3 if CR_keuze == "4/7" 
                  else 4)                                     
            #st.caption(f"Je kiest voor: {CR} extra redundantiebits")

            DE_keuze = st.radio(
                "Low Data Rate Optimization (DE)",
                ["enable DE", "disable DE"],
                index=1,
                horizontal=True
            )
            DE = 0 if DE_keuze == "disable DE" else 1

            t_preamble = preambleduur(n_pre_actueel, symbooltijd(sf, bb))
            t_payload = payloadduur(payload_sym(pl, sf, CRC, H, CR, DE), symbooltijd(sf, bb))
            pakketduur_ = pakketduur(t_preamble, t_payload)

            st.divider()
            st.write("Payload symbolen:", f"**{payload_sym(pl, sf, CRC, H, CR, DE)} symbolen**")
            st.write("Payload duur:", f"**{round(t_payload * 1000, 3)} ms**")
            st.write("Time on Air ($T_{packet}$):", f"**{round(pakketduur_ * 1000, 3)} ms**")

    # Onderste rij blokken: Energy & RF/Channel
    rij2_col1, rij2_col2 = st.columns(2)

    # ==========================================
    # BLOK 4: RF & CHANNEL (Pathloss & Ruis)
    # ==========================================
    with rij2_col2:
        with st.container(border=True):
            st.subheader("4. RF & Channel")


            p_tx = st.select_slider(
                "Zendvermogen [dBm]",  #afhankelijk van de chip
                options=list(STROOM_PTX.keys()),
                value=14              #zendvermogen
            )

            omgeving = st.radio(
                "Omgeving (@1,5m, 869.525MHz, 125kHz)",
                list(OMGEVING.keys()),
                index=0,
                horizontal=True
            )

            pl_d0 = OMGEVING[omgeving]["pl_d0"]
            n     = OMGEVING[omgeving]["n"]
            sigma = OMGEVING[omgeving]["sigma"]


            d = st.slider(
                "Afstand zender - ontvanger [m]",  #dit weglaten voor de grafiek te kunnen maken 
                min_value=1,
                max_value=2000,
                value=100
            )        

            temperatuur = st.slider(           #omgevingstemperatuur (later eventueel de temperatuur van de chip toevoegen)
                "Omgevingstemperatuur [K]",
                min_value=233,            
                max_value=320,
                value=290
            )

            chi = shadowing(sigma)                  
            pl_val = pathloss(pl_d0, n, d)                         
            rssi = p_ontvangen(p_tx, pl_val) #P_rx berekenen (P_tx en PL)
            ruis = ruisvloer(bb, temperatuur)

            st.divider()
            st.write("Gemiddeld Path loss:", f"**{round(pl_val, 3)} dB**")
            st.write("Ontvangen vermogen (RSSI):", f"**{round(rssi, 3)} dBm**")
            st.write("Ruisvloer (Noise):", f"**{round(ruis, 3)} dBm**")

    # ==========================================
    # BLOK 3: POWER & ENERGY (Single-event budget)
    # ==========================================
    with rij2_col1:
        with st.container(border=True):
            st.subheader("3. Power & Energy")

            e_beschikbaar = st.slider(              # directe bruikbare energie voor single-event transmissie
                "Beschikbare energie [µJ]",  
                min_value=50,            
                max_value=20000,
                value=1000,
                step=50
            )

            stroom = STROOM_PTX[p_tx] # stroom volgt uit gekozen zendvermogen (STM32WL datasheet)
            vermogentransmissie = vermogen_transmissie(spanning, stroom / 1000) # W
            e_tx = round(energie_transmissie(vermogentransmissie, pakketduur_) * 1e6, 3) # omgezet van J naar µJ

            st.divider()
            st.write("Spanning / Stroom (chip):", f"**{spanning} V / {stroom} mA**")
            st.write("Gebruikt vermogen:", f"**{round(vermogentransmissie * 1000, 3)} mW**")
            st.write("Energie kost ($E_{kost}$):", f"**{e_tx} µJ**")
            st.write("Beschikbare energie:", f"**{e_beschikbaar} µJ**")

            if e_tx <= e_beschikbaar:                               #eventueel een tabel voor overzicht. Eventueel een marge, en de twee energie's tonen naast elkaar
                st.success(f"Past binnen het budget (Marge: {round(e_beschikbaar - e_tx, 3)} µJ)")
            else:
                st.error(f"Past niet binnen het budget (Tekort: {round(e_tx - e_beschikbaar, 3)} µJ)")


# ==========================================
# BLOK 6: OPTIMALE INSTELLINGEN (Single-event optimizer)
# ==========================================
with st.container(border=True):
    st.subheader("6. Optimale LoRa instellingen voor een single-event")

    opt_col1, opt_col2, opt_col3 = st.columns([1.2, 1.2, 2.6])
    with opt_col1:
        doel_per = st.slider(
            "Gewenste maximale PER [%]",
            min_value=1,
            max_value=50,
            value=15
        )
    with opt_col2:
        st.write("")
        atypisch_opt = st.toggle(
            "Atypische SF1–SF4 testen",
            value=atypisch_sf
        )

    optimale_opties = vind_optimale_instellingen(
        e_beschikbaar, doel_per, spanning, pl, n_preamble, CRC, H, CR, omgeving, d0, atypisch_sf=atypisch_opt
    )
    beste_optie = optimale_opties[0] if len(optimale_opties) > 0 else None

    if beste_optie is not None:
        df_opties = pd.DataFrame(optimale_opties[:10])
        st.dataframe(df_opties, use_container_width=True, hide_index=True)
    else:
        st.error(f"Geen enkele LoRa instelling haalbaar binnen het budget van {e_beschikbaar} µJ.")


# ==========================================
# RECHTERKOLOM: VISUALISATIE & BEREIK
# ==========================================
with rechts:
    with st.container(border=True):
        # HEATMAP (interactief, transparante achtergrond)
        st.subheader("5. Bereik rond de zender (PER-zone)")


        max_straal = st.slider("Maximale afstand tot de zender [m]", min_value=100, max_value=2000, value=500, step=50)

        # raster over het vierkant [-max_straal, max_straal]²
        N = 200
        as_waarden = np.linspace(-max_straal, max_straal, N)
        X, Y = np.meshgrid(as_waarden, as_waarden)

        # afstand tot de zender (minimaal d0, anders log10(0))
        r = np.maximum(np.sqrt(X**2 + Y**2), d0)

        # zelfde functies als eerder, nu voor het hele raster (chi = 0)
        pl_h = pathloss(pl_d0, n, r)
        rssi_h = p_ontvangen(p_tx, pl_h)
        snr_h = rssi_h - ruisvloer(bb, temperatuur)
        per_h = per(pl_h, pl_drempel(p_tx, sf, bb), sigma)

        fig = go.Figure()

        fig.add_trace(go.Heatmap(
            x=as_waarden,
            y=as_waarden,
            z=per_h,
            zmin=0, zmax=100,
            colorscale="RdYlGn_r",
            zsmooth="best",                       # vloeiend vlak, geen cellen
            colorbar=dict(title="PER [%]"),
            customdata=np.dstack([r, rssi_h, snr_h]),
            hovertemplate=(
                "Afstand: %{customdata[0]:.0f} m<br>"
                "RSSI: %{customdata[1]:.1f} dBm<br>"
                "SNR: %{customdata[2]:.1f} dB<br>"
                "PER: %{z:.1f} %<extra></extra>"
            ),
        ))

        for niveau in (10, 50, 90):
            fig.add_trace(go.Contour(
                x=as_waarden, y=as_waarden, z=per_h,
                contours=dict(start=niveau, end=niveau, size=1,
                              coloring="lines", showlabels=True,
                              labelformat=".0f", labelfont=dict(size=11)),
                line=dict(color="rgba(0,0,0,0.6)", width=1.5),
                showscale=False,
                hoverinfo="skip",
            ))

        # zender in het midden
        fig.add_trace(go.Scatter(
            x=[0], y=[0], mode="markers", name="Zender",
            marker=dict(size=10, color="white", line=dict(color="black", width=2)),
            hovertemplate="Zender<extra></extra>",
            showlegend=False,
        ))

        fig.update_layout(
            width=700, height=620,
            paper_bgcolor="rgba(0,0,0,0)",        # transparante achtergrond
            plot_bgcolor="rgba(0,0,0,0)",
            margin=dict(l=10, r=10, t=10, b=10),
            xaxis=dict(title="x [m]", range=[-max_straal, max_straal], constrain="domain"),
            yaxis=dict(title="y [m]", range=[-max_straal, max_straal],
                       scaleanchor="x", scaleratio=1),   # vierkant
        )

        st.plotly_chart(fig, use_container_width=True)