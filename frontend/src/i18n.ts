import { createContext, useContext } from "react";

export type Language = "en" | "fr";

const en = {
  tagline: "Ask your documents. Every answer shows where it comes from.",
  drop: "Drop your documents here",
  drop_now: "Drop to add them to this notebook",
  choose: "Choose files",
  types: (types: string, size: number) => `${types}, up to ${size} MB each`,
  private: "Files stay on this computer. Only the model server you configured reads them.",
  notebooks: "Notebooks",
  new_notebook: "New notebook",
  untitled: "Untitled notebook",
  source_count: (n: number) => (n === 1 ? "1 source" : `${n} sources`),
  back_home: "All notebooks",
  rename: "Rename",
  delete: "Delete",
  cancel: "Cancel",
  close: "Close",
  back: "Back",
  copy: "Copy",
  copied: "Copied",
  retry: "Try again",
  model: "Model",
  language: "Language",
  loading: "Loading",

  delete_notebook: (name: string) => `Delete “${name}”?`,
  delete_notebook_text: "Its sources, conversation and notes will be erased.",
  delete_source: (name: string) => `Delete “${name}”?`,
  delete_source_text: "It will be erased from this notebook. Your original file is not touched.",
  delete_note: (name: string) => `Delete “${name}”?`,
  delete_note_text: "This can't be undone.",
  clear_chat: "Clear conversation",
  clear_chat_title: "Clear this conversation?",
  clear_chat_text: "The questions and answers will be erased. Notes and sources stay.",

  sources: "Sources",
  add_files: "Add files",
  paste_text: "Paste text",
  paste_title: "Title",
  paste_body: "Text",
  paste_add: "Add text",
  all_sources: "All sources",
  no_sources: "Add a document to start.",
  indexing: "Reading",
  adding: "Adding",
  open_source: (name: string) => `Open ${name}`,
  unit: { page: "page", slide: "slide", part: "part" },
  units: { page: "pages", slide: "slides", part: "parts" },

  chat: "Chat",
  ask: "Ask about your sources",
  ask_free: "Ask anything",
  no_selection: "No source selected: answers come from the model alone.",
  selection: (n: number, total: number) =>
    n === total ? `Answers from ${total === 1 ? "your source" : `all ${total} sources`}` : `Answers from ${n} of ${total} sources`,
  send: "Send",
  stop: "Stop",
  thinking: "Thinking",
  searching: (query: string) => `Searching “${query}”`,
  reading: (name: string, first: number, last: number) =>
    first === last ? `Reading ${name}, ${first}` : `Reading ${name}, ${first} to ${last}`,
  try_asking: "Try asking",
  save_note: "Save as note",
  saved: "Saved",
  citation: (n: number, name: string, unit: string, page: number) =>
    `Citation ${n}: ${name}, ${unit} ${page}`,

  notes: "Notes",
  write: "Write from the sources",
  kinds: {
    briefing: "Briefing",
    study_guide: "Study guide",
    faq: "FAQ",
    timeline: "Timeline",
  },
  kinds_hint: {
    briefing: "The essentials on one page",
    study_guide: "Key ideas, glossary, review questions",
    faq: "The questions a reader would ask",
    timeline: "Dated events in order",
  },
  no_notes: "Notes you write or save will appear here.",
  writing: "Writing",
  download: "Download as Markdown",
  coverage: (percent: number) =>
    `These sources are long: this note is based on about ${percent}% of their text, spread evenly.`,
  source_gone: "This source has been deleted. Here is the passage that was cited:",

  problems: {
    llm_unreachable: "The model server can't be reached",
    llm_timeout: "The model server is too slow to answer",
    llm_auth: "The model server refused the API key",
    llm_error: "The model server has a problem",
    no_model: "There is no chat model yet",
    model_missing: "The chat model is not installed",
    embed_model_missing: "One small model is missing, to search your documents",
    embed_unreachable: "The embedding server can't be reached",
    small_context: "The model can only read a little at a time",
  } as Record<string, string>,
  fixes: {
    ollama_start: "Install Ollama from ollama.com and start it, or point ChatDoc+ to another server.",
    pull: "Run this in a terminal:",
    check_url: "Check that this address is right and that the server is running:",
    check_key: "Check CHATDOC_LLM_API_KEY, then restart ChatDoc+.",
    context: (size: string) =>
      `Its context window is ${size} tokens. Raise “Context length” in Ollama's settings to 16k or more for better answers.`,
  },
  errors: {
    app_stopped: "ChatDoc+ has stopped. Start it again, then reload this page.",
    llm_unreachable: "The model server can't be reached.",
    llm_timeout: "The model took too long to answer.",
    llm_auth: "The model server refused the API key.",
    no_model: "There is no chat model yet.",
    model_missing: "The model server doesn't have this model.",
    empty_answer: "The model returned an empty answer. Try again, or try another model.",
    duplicate: "This document is already in the notebook.",
    unsupported: "This file type is not supported.",
    unreadable: "This file can't be read. It may be damaged.",
    no_text: "There is no text in this file. If it is a scan, run it through OCR first.",
    pdf_encrypted: "This PDF is protected by a password.",
    too_large: "This file is too large.",
    interrupted: "ChatDoc+ was stopped while writing this note.",
    no_sources: "Select at least one source.",
    not_found: "This no longer exists.",
  } as Record<string, string>,
};

const fr: typeof en = {
  tagline: "Interrogez vos documents. Chaque réponse montre d'où elle vient.",
  drop: "Déposez vos documents ici",
  drop_now: "Déposez-les pour les ajouter à ce carnet",
  choose: "Choisir des fichiers",
  types: (types, size) => `${types}, jusqu'à ${size} Mo chacun`,
  private: "Vos fichiers restent sur cet ordinateur. Seul le serveur de modèles configuré les lit.",
  notebooks: "Carnets",
  new_notebook: "Nouveau carnet",
  untitled: "Carnet sans titre",
  source_count: (n) => (n < 2 ? `${n} source` : `${n} sources`),
  back_home: "Tous les carnets",
  rename: "Renommer",
  delete: "Supprimer",
  cancel: "Annuler",
  close: "Fermer",
  back: "Retour",
  copy: "Copier",
  copied: "Copié",
  retry: "Réessayer",
  model: "Modèle",
  language: "Langue",
  loading: "Chargement",

  delete_notebook: (name) => `Supprimer « ${name} » ?`,
  delete_notebook_text: "Ses sources, sa conversation et ses notes seront effacées.",
  delete_source: (name) => `Supprimer « ${name} » ?`,
  delete_source_text: "La source sera effacée de ce carnet. Votre fichier d'origine n'est pas touché.",
  delete_note: (name) => `Supprimer « ${name} » ?`,
  delete_note_text: "Cette action est définitive.",
  clear_chat: "Effacer la conversation",
  clear_chat_title: "Effacer cette conversation ?",
  clear_chat_text: "Les questions et réponses seront effacées. Les notes et les sources restent.",

  sources: "Sources",
  add_files: "Ajouter des fichiers",
  paste_text: "Coller du texte",
  paste_title: "Titre",
  paste_body: "Texte",
  paste_add: "Ajouter le texte",
  all_sources: "Toutes les sources",
  no_sources: "Ajoutez un document pour commencer.",
  indexing: "Lecture",
  adding: "Ajout",
  open_source: (name) => `Ouvrir ${name}`,
  unit: { page: "page", slide: "diapo", part: "partie" },
  units: { page: "pages", slide: "diapos", part: "parties" },

  chat: "Discussion",
  ask: "Posez une question sur vos sources",
  ask_free: "Posez une question",
  no_selection: "Aucune source cochée : le modèle répond seul.",
  selection: (n, total) =>
    n === total
      ? `Réponses à partir de ${total === 1 ? "votre source" : `vos ${total} sources`}`
      : `Réponses à partir de ${n} source${n > 1 ? "s" : ""} sur ${total}`,
  send: "Envoyer",
  stop: "Arrêter",
  thinking: "Réflexion",
  searching: (query) => `Recherche de « ${query} »`,
  reading: (name, first, last) =>
    first === last ? `Lecture de ${name}, ${first}` : `Lecture de ${name}, ${first} à ${last}`,
  try_asking: "Pour commencer",
  save_note: "Garder en note",
  saved: "Gardé",
  citation: (n, name, unit, page) => `Citation ${n} : ${name}, ${unit} ${page}`,

  notes: "Notes",
  write: "Rédiger à partir des sources",
  kinds: {
    briefing: "Synthèse",
    study_guide: "Fiche de révision",
    faq: "FAQ",
    timeline: "Chronologie",
  },
  kinds_hint: {
    briefing: "L'essentiel en une page",
    study_guide: "Idées clés, glossaire, questions",
    faq: "Les questions qu'un lecteur se pose",
    timeline: "Les événements datés, dans l'ordre",
  },
  no_notes: "Les notes rédigées ou gardées apparaîtront ici.",
  writing: "Rédaction",
  download: "Télécharger en Markdown",
  coverage: (percent) =>
    `Ces sources sont longues : cette note s'appuie sur environ ${percent} % de leur texte, réparti uniformément.`,
  source_gone: "Cette source a été supprimée. Voici le passage qui était cité :",

  problems: {
    llm_unreachable: "Le serveur de modèles est injoignable",
    llm_timeout: "Le serveur de modèles met trop de temps à répondre",
    llm_auth: "Le serveur de modèles a refusé la clé d'API",
    llm_error: "Le serveur de modèles a un problème",
    no_model: "Il n'y a pas encore de modèle de discussion",
    model_missing: "Le modèle de discussion n'est pas installé",
    embed_model_missing: "Il manque un petit modèle, pour chercher dans vos documents",
    embed_unreachable: "Le serveur d'embeddings est injoignable",
    small_context: "Le modèle ne peut lire que peu de texte à la fois",
  },
  fixes: {
    ollama_start: "Installez Ollama depuis ollama.com et lancez-le, ou indiquez un autre serveur.",
    pull: "Lancez cette commande dans un terminal :",
    check_url: "Vérifiez que cette adresse est la bonne et que le serveur est lancé :",
    check_key: "Vérifiez CHATDOC_LLM_API_KEY, puis relancez ChatDoc+.",
    context: (size) =>
      `Sa fenêtre de contexte est de ${size} tokens. Montez « Context length » à 16k ou plus dans les réglages d'Ollama pour de meilleures réponses.`,
  },
  errors: {
    app_stopped: "ChatDoc+ s'est arrêté. Relancez-le, puis rechargez cette page.",
    llm_unreachable: "Le serveur de modèles est injoignable.",
    llm_timeout: "Le modèle a mis trop de temps à répondre.",
    llm_auth: "Le serveur de modèles a refusé la clé d'API.",
    no_model: "Il n'y a pas encore de modèle de discussion.",
    model_missing: "Le serveur de modèles n'a pas ce modèle.",
    empty_answer: "Le modèle a renvoyé une réponse vide. Réessayez, ou changez de modèle.",
    duplicate: "Ce document est déjà dans le carnet.",
    unsupported: "Ce type de fichier n'est pas pris en charge.",
    unreadable: "Ce fichier est illisible. Il est peut-être endommagé.",
    no_text: "Il n'y a pas de texte dans ce fichier. Si c'est un scan, passez-le d'abord à l'OCR.",
    pdf_encrypted: "Ce PDF est protégé par un mot de passe.",
    too_large: "Ce fichier est trop volumineux.",
    interrupted: "ChatDoc+ a été arrêté pendant la rédaction de cette note.",
    no_sources: "Cochez au moins une source.",
    not_found: "Cet élément n'existe plus.",
  },
};

export const dictionaries = { en, fr };
export type Dictionary = typeof en;

export function initialLanguage(): Language {
  const saved = localStorage.getItem("language");
  if (saved === "en" || saved === "fr") return saved;
  return navigator.language.toLowerCase().startsWith("fr") ? "fr" : "en";
}

export const LanguageContext = createContext<Language>("en");
export const useLanguage = () => useContext(LanguageContext);
export const useText = () => dictionaries[useLanguage()];

/** A message for an error code, or the server's own words when there is none. */
export function errorText(t: Dictionary, error: unknown): string {
  const { code, message } = error as { code?: string; message?: string };
  return (code && t.errors[code]) || message || String(error);
}
