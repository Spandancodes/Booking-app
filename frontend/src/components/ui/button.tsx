import * as React from 'react';
import {Slot} from '@radix-ui/react-slot';
import {cva,type VariantProps} from 'class-variance-authority';
import {cn} from '@/lib/utils';
const variants=cva('inline-flex items-center justify-center rounded-md px-4 py-2 text-sm font-medium focus-visible:outline-2 disabled:opacity-50',{variants:{variant:{default:'bg-neutral-900 text-white',outline:'border bg-white text-neutral-900'}},defaultVariants:{variant:'default'}});
export function Button({className,variant,asChild=false,...props}:React.ButtonHTMLAttributes<HTMLButtonElement>&VariantProps<typeof variants>&{asChild?:boolean}) {const Comp=asChild?Slot:'button';return <Comp className={cn(variants({variant,className}))} {...props}/>;}
