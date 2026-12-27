<script lang="ts">
	import type { ProviderType } from '$lib/types';

	let {
		provider,
		size = 20
	}: {
		provider: ProviderType | 'docker' | 'podman';
		size?: number;
	} = $props();
</script>

{#if provider === 'ollama'}
	<!-- Official Ollama silhouette mark -->
	<svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
		<path
			d="M7.5 4.2C6.8 3 5.5 2.5 5 3.2c-.5.7-.3 2.5.4 3.8-.8 1-1.4 2.5-1.4 4.3 0 3.7 2.8 6.7 8 6.7s8-3 8-6.7c0-1.8-.6-3.3-1.4-4.3.7-1.3.9-3.1.4-3.8-.5-.7-1.8-.2-2.5 1-1.3-.5-2.9-.8-4.5-.8s-3.2.3-4.5.8Z"
			stroke="currentColor"
			stroke-width="1.75"
			stroke-linejoin="round"
		/>
		<circle cx="9.2" cy="11.2" r="1.1" fill="currentColor" />
		<circle cx="14.8" cy="11.2" r="1.1" fill="currentColor" />
		<path d="M10.8 13.8c.7.6 1.7.6 2.4 0" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
	</svg>
{:else if provider === 'openai'}
	<!-- OpenAI Simple Icons mark -->
	<svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
		<path
			d="M22.282 9.821a5.985 5.985 0 0 0-.516-4.91 6.046 6.046 0 0 0-6.51-2.9A6.065 6.065 0 0 0 4.981 4.18a5.985 5.985 0 0 0-3.998 2.9 6.046 6.046 0 0 0 .743 7.097 5.98 5.98 0 0 0 .51 4.911 6.051 6.051 0 0 0 6.515 2.9A5.985 5.985 0 0 0 13.26 24a6.056 6.056 0 0 0 5.772-4.206 5.99 5.99 0 0 0 3.997-2.9 6.056 6.056 0 0 0-.747-7.073zM13.26 22.43a4.476 4.476 0 0 1-2.876-1.04l.141-.081 4.779-2.758a.795.795 0 0 0 .392-.681v-6.737l2.02 1.168a.071.071 0 0 1 .038.052v5.583a4.504 4.504 0 0 1-4.494 4.494zM3.6 18.304a4.47 4.47 0 0 1-.535-3.014l.142.085 4.783 2.759a.771.771 0 0 0 .78 0l5.843-3.369v2.332a.08.08 0 0 1-.033.062L9.74 19.95a4.5 4.5 0 0 1-6.14-1.646zM2.34 7.896a4.485 4.485 0 0 1 2.366-1.973V11.6a.766.766 0 0 0 .388.676l5.815 3.355-2.02 1.168a.076.076 0 0 1-.071 0l-4.83-2.786A4.504 4.504 0 0 1 2.34 7.872zm16.597 3.855l-5.833-3.387L15.119 7.2a.076.076 0 0 1 .071 0l4.83 2.791a4.494 4.494 0 0 1-.676 8.105v-5.678a.79.79 0 0 0-.407-.667zm2.01-3.023l-.141-.085-4.774-2.782a.776.776 0 0 0-.785 0L9.409 9.23V6.897a.066.066 0 0 1 .028-.061l4.83-2.787a4.5 4.5 0 0 1 6.68 4.66zm-12.64 4.135l-2.02-1.164a.08.08 0 0 1-.038-.057V6.075a4.5 4.5 0 0 1 7.375-3.453l-.142.08L8.704 5.46a.795.795 0 0 0-.393.681zm1.097-2.365l2.602-1.5 2.607 1.5v2.999l-2.597 1.5-2.607-1.5z"
		/>
	</svg>
{:else if provider === 'anthropic'}
	<!-- Anthropic Simple Icons mark -->
	<svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
		<path
			d="M17.304 3.541h-3.672l6.696 16.918h3.672L17.304 3.541Zm-10.608 0L0 20.459h3.744l1.369-3.553h7.005l1.369 3.553h3.744L10.535 3.541H6.696Zm-.372 10.323 2.29-5.945 2.29 5.945H6.324Z"
		/>
	</svg>
{:else if provider === 'gemini'}
	<!-- Google Gemini Simple Icons 4-point sparkle -->
	<svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
		<path
			d="M12 24A14.304 14.304 0 0 0 0 12 14.304 14.304 0 0 0 12 0a14.305 14.305 0 0 0 12 12 14.305 14.305 0 0 0-12 12"
		/>
	</svg>
{:else if provider === 'llamacpp'}
	<!-- llama.cpp / C++ local runtime mark -->
	<svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
		<rect x="3" y="4" width="18" height="16" rx="3" stroke="currentColor" stroke-width="1.75" />
		<path d="M7.5 10.5L10 12.5L7.5 14.5" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" />
		<path d="M12.5 14.5H16.5" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" />
	</svg>
{:else if provider === 'lmstudio'}
	<!-- LM Studio mark -->
	<svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
		<path d="M4 7.5L12 3L20 7.5V16.5L12 21L4 16.5V7.5Z" stroke="currentColor" stroke-width="1.75" stroke-linejoin="round" />
		<path d="M8.5 14.5V9.5L12 12.5L15.5 9.5V14.5" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" />
	</svg>
{:else if provider === 'vllm'}
	<!-- vLLM fast inference mark -->
	<svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
		<path d="M4 6L10.5 19L15 10.5" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" />
		<path d="M13.5 5H20L16.5 12H20.5L14 20" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" />
	</svg>
{:else if provider === 'docker'}
	<!-- Devicon Docker whale mark -->
	<svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
		<path
			d="M13.98 11.08h2.12a.19.19 0 0 0 .19-.19V8.99a.19.19 0 0 0-.19-.19h-2.12a.19.19 0 0 0-.19.19v1.9c0 .1.08.19.19.19zm-2.95 0h2.12a.19.19 0 0 0 .19-.19V8.99a.19.19 0 0 0-.19-.19h-2.12a.19.19 0 0 0-.19.19v1.9c0 .1.08.19.19.19zm-2.95 0h2.12a.19.19 0 0 0 .19-.19V8.99a.19.19 0 0 0-.19-.19H8.08a.19.19 0 0 0-.19.19v1.9c0 .1.09.19.19.19zm-2.95 0h2.12a.19.19 0 0 0 .19-.19V8.99a.19.19 0 0 0-.19-.19H5.13a.19.19 0 0 0-.19.19v1.9c0 .1.08.19.19.19zm2.95-2.93h2.12a.19.19 0 0 0 .19-.19V6.05a.19.19 0 0 0-.19-.19H8.08a.19.19 0 0 0-.19.19v1.91c0 .1.09.19.19.19zm2.95 0h2.12a.19.19 0 0 0 .19-.19V6.05a.19.19 0 0 0-.19-.19h-2.12a.19.19 0 0 0-.19.19v1.91c0 .1.08.19.19.19zm0-2.94h2.12a.19.19 0 0 0 .19-.19V3.11a.19.19 0 0 0-.19-.19h-2.12a.19.19 0 0 0-.19.19v1.91c0 .11.08.19.19.19zm11.4 6.53c-.48-.32-1.57-.44-2.42-.28a3.13 3.13 0 0 0-1.42-2.29l-.29-.19-.19.29c-.38.58-.5 1.54-.45 2.25.03.52.2.99.49 1.38-.73.41-1.6.5-2.41.5H2.15a.35.35 0 0 0-.35.35c-.08 2.23.51 4.46 1.88 6.08 1.55 1.83 3.87 2.77 6.89 2.77 6.55 0 11.41-3.01 13.66-8.48.88.04 2.79.01 3.77-1.86l.15-.29-.27-.19z"
		/>
	</svg>
{:else if provider === 'podman'}
	<!-- Devicon Podman container mark -->
	<svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
		<path d="M12 2.5L20 7V17L12 21.5L4 17V7L12 2.5Z" stroke="currentColor" stroke-width="1.75" stroke-linejoin="round" />
		<circle cx="9.5" cy="11" r="1.1" fill="currentColor" />
		<circle cx="14.5" cy="11" r="1.1" fill="currentColor" />
		<path d="M9.5 14.5C10.5 15.5 13.5 15.5 14.5 14.5" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
	</svg>
{:else}
	<!-- Generic OpenAI-Compatible API endpoint -->
	<svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
		<circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="1.75" />
		<path d="M3.6 9.5H20.4M3.6 14.5H20.4M12 3C9.8 6 9.8 18 12 21M12 3C14.2 6 14.2 18 12 21" stroke="currentColor" stroke-width="1.5" />
	</svg>
{/if}
