import streamlit as st
import networkx as nx
import matplotlib.pyplot as plt
import io
from typing import List, Dict, Any

def create_interaction_graph(interactions: List[Dict[str, Any]]) -> None:
    """Create an interactive visualization of drug interactions."""
    if not interactions:
        return
    
    # Create a graph
    G = nx.Graph()
    
    # Define severity colors
    severity_colors = {
        "Major": "#ff4b4b",       # Red
        "Moderate": "#ffa500",    # Orange
        "Minor": "#ffeb3b",       # Yellow
        "Unknown": "#808080"      # Gray
    }
    
    # Add nodes and edges
    edge_colors = []
    edge_labels = {}
    
    for inter in interactions:
        drug_a = inter["drug_a"]
        drug_b = inter["drug_b"]
        severity = inter.get("severity", "Unknown")
        
        # Add nodes if they don't exist
        if drug_a not in G:
            G.add_node(drug_a)
        if drug_b not in G:
            G.add_node(drug_b)
        
        # Add edge
        G.add_edge(drug_a, drug_b)
        edge_colors.append(severity_colors.get(severity, severity_colors["Unknown"]))
        edge_labels[(drug_a, drug_b)] = severity
    
    # Create figure
    plt.figure(figsize=(10, 8))
    
    # Use spring layout for better spacing
    pos = nx.spring_layout(G)
    
    # Draw the graph
    nx.draw(G, pos, 
            with_labels=True,
            node_color='lightblue',
            node_size=2000,
            font_size=8,
            font_weight='bold',
            edge_color=edge_colors,
            width=2)
    
    # Add edge labels
    nx.draw_networkx_edge_labels(G, pos, edge_labels=edge_labels, font_size=8)
    
    # Add legend
    legend_elements = [plt.Line2D([0], [0], color=color, label=severity, linewidth=2)
                      for severity, color in severity_colors.items()]
    plt.legend(handles=legend_elements, loc='upper left', bbox_to_anchor=(1, 1))
    
    # Save to buffer
    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight', dpi=300)
    buf.seek(0)
    plt.close()
    
    return buf

def display_interaction_details(interactions: List[Dict[str, Any]]) -> None:
    """Display detailed interaction information in a structured format."""
    if not interactions:
        st.success("✅ No interactions detected between the current medications")
        return
    
    # Display graph
    graph_buf = create_interaction_graph(interactions)
    if graph_buf:
        st.image(graph_buf, caption="Drug Interaction Network", use_column_width=True)
    
    # Group interactions by severity
    severity_groups = {
        "Major": [],
        "Moderate": [],
        "Minor": [],
        "Unknown": []
    }
    
    for inter in interactions:
        severity = inter.get("severity", "Unknown")
        severity_groups[severity].append(inter)
    
    # Display interactions by severity with expandable sections
    for severity, interactions_list in severity_groups.items():
        if not interactions_list:
            continue
        
        # Choose appropriate color and icon
        if severity == "Major":
            color = "🔴"
        elif severity == "Moderate":
            color = "🟡"
        elif severity == "Minor":
            color = "🟢"
        else:
            color = "⚪"
        
        st.markdown(f"### {color} {severity} Interactions")
        
        # Create a clean table for each severity level
        for inter in interactions_list:
            with st.container():
                st.markdown(f"""
                **{inter['drug_a']} × {inter['drug_b']}**
                - **Effect:** {inter.get('effect', 'Not specified')}
                - **Management:** {inter.get('management', 'Consult healthcare provider')}
                """)
                st.markdown("---")